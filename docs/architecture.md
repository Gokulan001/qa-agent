# Architecture

How a run flows through the system, what each stage does, the HTTP API, and where things live in the repository. The state-machine diagram is in the [README](../README.md#architecture); the reasoning behind the main choices is in [Engineering decisions](engineering-decisions.md).

**Contents:** [Safe LLM-to-automation](#safe-llm-to-automation) · [Pipeline stages](#pipeline-stages) · [API reference](#api-reference) · [Project structure](#project-structure)

---

## Safe LLM-to-automation

The LLM never writes or sees Playwright code. The planner returns a structured plan: an ordered list of steps, each one an **action name** from a fixed registry plus parameters, for example `["login", "navigate_to_menu", "add_item_to_cart", "view_cart", "proceed_to_checkout"]`. A pre-built action library ([`backend/app/actions/flavorjet.py`](../backend/app/actions/flavorjet.py)) maps each name to a real async Playwright function with deterministic waits and error handling. The registry holds 22 actions.

The plan is checked in code before anything runs ([`plan_validator.py`](../backend/app/execution/plan_validator.py)):

- every action name must be in the registry;
- every parameter must be one the action supports, with a valid value (an allowed enum value, or a whole number where one is required);
- no placeholders (`<UNKNOWN>`, `default`, an empty string) and no unverified shortcuts (`quick_add_item` is refused unless the instruction asks for a quick add).

A plan with problems is sent back to the model **once**, with the exact problems listed. If it is still invalid, the run stops as an Agent error before a browser is launched. This check exists because the eval harness showed that the prompt alone is not enough: the planner invented actions such as `apply_promo_code` and `delete_account`. Adding the code check, together with prompt rules, took the planner from 70.3% to 94.6% on the golden set (see [`backend/evals/FINDINGS.md`](../backend/evals/FINDINGS.md)).

What this buys:

- The LLM cannot break the browser. It can only select from known operations, and every selection is validated.
- Action functions have no LLM dependency, so they can be run and debugged on their own.
- Adding an action is a Playwright function plus entries in the registries, not a prompt rewrite. Contract tests fail if the registries drift apart.
- Recovery logic (retry chains, idempotency checks) lives in Python.

---

## Pipeline stages

The pipeline is a LangGraph state machine: planner → executor → validator, then either a success report or the failure path (analyzer → reporter → human review → Jira). Only the three LLM stages need judgment; everything else is deterministic Python. A passing run makes one LLM call (the planner), a failing run makes three. A plan correction or a human-requested replan adds more.

| Stage | What happens | LLM? |
|-------|-------------|------|
| **Planner** ([`planner.py`](../backend/app/nodes/planner.py)) | Parses the natural-language instruction into a `TestExecutionPlan`: ordered action steps with parameters, plus flow template keys used to resolve assertions. The plan is validated in code (above) and corrected once if needed | Yes |
| **Executor** ([`executor.py`](../backend/app/nodes/executor.py)) | Launches Chromium, dispatches each action from the registry, runs per-action validation profiles after each step, and captures a screenshot when a step or an assertion fails. The browser session is always closed, even if the node crashes mid-run (`try/finally`, each resource closed independently). On failure, classifies the exception (timeout, element-not-found, stale element, modal-blocked, navigation failure) and retries with the strategy chain mapped to that type, for example timeout → wait-and-retry → reload, modal-blocked → dismiss-and-retry. In practice most Playwright failures surface as timeouts, so the modal and stale-element chains are rarely reached (see [Scope, trade-offs and known gaps](engineering-decisions.md#scope-trade-offs-and-known-gaps)) | No |
| **Validator** ([`validator.py`](../backend/app/nodes/validator.py)) | Aggregates the assertion results the executor recorded after each step (text visibility, URL conditions, element presence) into one pass/fail verdict. The graph routes to the failure path if any assertion failed **or** a high-severity network error was captured | No |
| **Failure Analyzer** ([`failure_analyzer.py`](../backend/app/nodes/failure_analyzer.py)) | Receives failed assertions, execution errors and browser evidence. Produces a root cause summary, technical explanation, business impact, failure category and recommended next action. Severity is set by code from the number of failed assertions (3 or more is CRITICAL, 2 is HIGH, otherwise MEDIUM). If the LLM call fails, a rule-based analysis built only from the recorded failed checks, failed steps and captured API failures is used instead | Yes |
| **QA Reporter** ([`reporter.py`](../backend/app/nodes/reporter.py)) | The LLM writes the issue summary, evidence summary and recommended fix; reproduction steps, expected vs actual behavior and severity are always built in code from the plan and the analysis. If the LLM call fails, the LLM-written wording is replaced by a rule-based summary | Yes |
| **Human Review** ([`human_review.py`](../backend/app/nodes/human_review.py)) | Pauses the graph via `interrupt()`. Run state is checkpointed (SQLite locally, Postgres when `DATABASE_URL` is set). Resumes on `POST /runs/{id}/decision`. Supports Approve / Rerun (once, because each rerun replays the full Playwright flow) / Replan (up to 2). A rerun or replan requested past its limit is treated as an approval, and the limits are enforced only in the review node | No |
| **Jira** ([`jira.py`](../backend/app/nodes/jira.py)) | Creates a real Jira ticket with an ADF-formatted description (summary, reproduction steps, expected vs actual behavior, recommended fix, high-severity console errors, failed network calls and a metadata block that includes the severity), the labels `qa-agent`, `ai-generated` (or `rule-based-report`) and `qa-<run id>`, and the failure screenshots attached. If Jira fails, the reason is saved on the run and the ticket can be created again from the run page | No |

---

## API reference

| Endpoint | Method | Purpose |
|----------|--------|---------|
| `/health` | GET | Liveness check. Reports the deployed `version` (git commit). The only endpoint that needs no API key |
| `/run` | POST | Start a new QA run (accepts `user_instruction`, optional `demo_scenario`) |
| `/runs` | GET | List all runs (summary view) |
| `/stats` | GET | Aggregate counts by status |
| `/runs/{run_id}` | GET | Full run detail (plan, results, evidence, report) |
| `/runs/{run_id}/decision` | POST | Submit a human review decision (approve / rerun / replan) |
| `/runs/{run_id}/resume` | POST | Retry a run that stopped with an Agent error, from the step that stopped (409 if it can't be resumed) |
| `/runs/{run_id}/replay` | POST | Start a new run from a saved stage of this run. Body `{"from_stage": "execution"}` runs the same plan again, `"analysis"` writes a new analysis from the saved result (409 if not possible) |
| `/runs/{run_id}/jira` | POST | Try again to create the Jira ticket of a run whose first attempt failed. Returns `jira_issue_key` or `jira_error` (409 if the run has a ticket or never failed to file one) |
| `/runs/{run_id}/evidence` | GET | Evidence bundle (screenshots, console logs, network logs) |
| `/runs/{run_id}/report` | GET | Structured QA report |
| `/runs/{run_id}/artifacts/{artifact_id}` | GET | Serve a screenshot (from Supabase Storage or the local folder) |
| `/runs/{run_id}/stream` | GET | Real-time SSE stream of execution events |

When `QA_API_KEY` is set, every endpoint above except `/health` answers `401` unless the request has a matching `X-API-Key` header. See [Configuration](configuration.md).

---

## Project structure

```text
.github/
├── workflows/
│   ├── ci.yml                  # Pull requests: backend tests, frontend lint + build, Docker image smoke test
│   ├── deploy.yml              # On main: CI, then publish and deploy the backend (AWS) and optionally the dashboard (Vercel)
│   └── backend-power.yml       # Manual: start or stop the deployed backend (idle = no cost)
└── dependabot.yml              # Monthly update pull requests (Actions, npm, Docker)

backend/
├── app/
│   ├── main.py                 # FastAPI app, CORS, SSE endpoint, lifespan
│   ├── auth.py                 # X-API-Key check applied to every route except /health
│   ├── startup.py              # Production config check + single-instance lock
│   ├── graph.py                # LangGraph state machine wiring
│   ├── service.py              # Run orchestration (start, resume, retry, replay, startup recovery)
│   ├── llm.py                  # LLM client: timeout, retries, readable provider errors
│   ├── actions/
│   │   └── flavorjet.py        # 22 Playwright action functions (the action library)
│   ├── nodes/
│   │   ├── planner.py          # LLM → TestExecutionPlan (structured output)
│   │   ├── executor.py         # Action registry, dispatch, recovery chain, evidence collection
│   │   ├── validator.py        # Rule-based assertion engine (text/URL/element)
│   │   ├── failure_analyzer.py # LLM → root cause analysis
│   │   ├── reporter.py         # LLM → StructuredQAReport
│   │   ├── human_review.py     # LangGraph interrupt() + checkpoint
│   │   ├── jira.py             # Real Jira API (ADF-formatted tickets)
│   │   └── success.py          # Pass-through for green runs
│   ├── execution/
│   │   ├── plan_validator.py   # Checks the planner's plan against the action registry before anything runs
│   │   ├── recovery.py         # Failure classification + cascading recovery strategies
│   │   ├── assertion_engine.py # Assertion evaluation
│   │   ├── action_validation_profiles.py  # Per-action expected outcomes
│   │   ├── screenshot_capture.py
│   │   ├── fallback_reports.py # Rule-based analysis and report when the LLM is unavailable
│   │   ├── security_sanitizer.py  # Secret redaction + cleaning of text from the app under test
│   │   └── observability.py    # Console/network log capture
│   ├── models/                 # Pydantic schemas, enums, API DTOs
│   ├── persistence/            # SQLAlchemy models, repository, mappers, Postgres/SQLite checkpointer, screenshot storage
│   └── streaming/
│       └── event_bus.py        # In-memory asyncio.Queue per run → SSE
├── evals/                      # Eval harness: golden datasets, scorers, LLM judge, regression baseline (see evals/README.md)
├── scripts/
│   ├── smoke_test_image.sh     # Starts the image next to a Postgres and checks it (used by CI)
│   └── backend-power.sh        # Start/stop the deployed backend from a terminal
├── Dockerfile                  # Headless-Chromium image, non-root, one worker
├── requirements.txt            # Pinned runtime packages
├── requirements-dev.txt        # + pytest
└── constraints.txt             # Exact versions of everything they install

frontend/
├── src/
│   ├── app/                    # Next.js App Router pages (control center, runs, run detail, analysis, evidence, analytics)
│   ├── components/             # UI: timeline, evidence, analysis, analytics, runs, layout, primitives
│   ├── config/                 # Environment, navigation, data source toggle, API key storage
│   ├── hooks/                  # Custom React hooks
│   ├── lib/
│   │   ├── api/                # Fetch wrappers for backend endpoints
│   │   ├── mocks/              # 6 scenario fixtures for mock mode
│   │   ├── query/              # TanStack Query keys + hooks (including the SSE run stream)
│   │   └── format/             # Display formatters
│   ├── motion/                 # Framer Motion variants + transitions
│   └── types/                  # TypeScript type definitions
└── package.json

docs/                           # This documentation
```
