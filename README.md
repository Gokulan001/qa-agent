# QA Agent

**Autonomous AI frontend QA — natural language to Jira ticket in one shot.**

![Python 3.11](https://img.shields.io/badge/Python-3.11-blue)
![FastAPI](https://img.shields.io/badge/FastAPI-latest-009688)
![Next.js 16](https://img.shields.io/badge/Next.js-16-black)
![LangGraph](https://img.shields.io/badge/LangGraph-stateful-purple)
![Portfolio project](https://img.shields.io/badge/status-portfolio_project-lightgrey)

<!-- TODO: Add demo GIF showing a full run (instruction → execution → Jira ticket) -->

---

## Why This Exists

Manual QA is slow, expensive, and inconsistent. Existing AI testing tools either hallucinate brittle Playwright code or require hand-coded test scripts. This agent takes a different approach: the LLM plans *what* to test using a constrained action vocabulary, and deterministic Python executes *how* — no generated code ever touches the browser. The result is a system that's cheap to run (3 LLM calls per test), reliable (validated action names, not freeform code), and produces real artifacts: structured failure analysis, QA reports, and Jira tickets with a human approval gate.

---

## Architecture

The pipeline is a LangGraph state machine with conditional routing and a human-in-the-loop interrupt:

```mermaid
flowchart TD
    START([Start]) --> Planner

    subgraph "LLM Call 1"
        Planner[Test Planner]
    end

    Planner --> Executor[Test Executor<br/>Playwright actions + recovery]
    Executor --> Validator[Execution Validator<br/>Rule-based assertions]

    Validator -->|"FAILED or HIGH-signal evidence"| FailureAnalysis
    Validator -->|"PASSED"| Success[Success Report → END]

    subgraph "LLM Call 2"
        FailureAnalysis[Failure Analyzer]
    end

    FailureAnalysis --> Reporter

    subgraph "LLM Call 3"
        Reporter[QA Report Generator]
    end

    Reporter --> HumanReview[Human Review<br/>interrupt + checkpoint]

    HumanReview -->|"Approve"| Jira[Jira Ticket Creator → END]
    HumanReview -->|"Rerun"| Executor
    HumanReview -->|"Replan"| Planner
```

**Only 3 LLM calls per run.** Execution, validation, evidence capture, recovery, routing, and persistence are all deterministic Python. This is a deliberate cost/reliability tradeoff — LLM calls are expensive and non-deterministic, so they're used only where judgment is required (planning, root-cause analysis, report writing) and nowhere else.

---

## The Core Design Decision: Safe LLM-to-Automation

The LLM never writes or sees Playwright code. It returns **action names** — a validated enum/string list like `["login", "navigate_to_menu", "add_item_to_cart", "view_cart", "proceed_to_checkout"]`. Pydantic validates these names against a supported actions registry. A pre-built action library (`backend/app/actions/flavorjet.py`) maps each name to a real async Playwright function with deterministic waits and error handling.

This means:
- The LLM cannot break the browser — it can only select from known-safe operations
- Action functions are tested independently of the LLM
- Adding a new action is a single function + registry entry, not a prompt rewrite
- Recovery logic (retry chains, idempotency checks) lives in Python, not in hope

---

## Engineering Decisions

**Async Playwright, not sync.** LangGraph runs nodes inside an asyncio loop. `sync_playwright` crashes when invoked inside an existing event loop (discovered during rerun implementation). The entire action library is `async_playwright` — no `nest_asyncio` hacks.

**Two-dimension run status.** A run has separate `execution_status` (RUNNING / COMPLETED / FAILED) and `review_status` (NOT_REQUIRED / PENDING / APPROVED / REJECTED). A run can be FAILED *and* PENDING_REVIEW simultaneously — a single combined enum can't express this cleanly.

**Persistence lives in the service layer, not graph nodes.** DB writes happen in the code that wraps `ainvoke`, keeping graph nodes pure business logic with no database coupling. The graph remains testable without a database.

**RunRecord = queryable columns + JSON blob.** Dashboard-filtered fields (status, timestamps, instruction) are real SQL columns for fast queries. The heavy nested evidence tree lives in a `detail_json` blob, loaded only on detail views. This avoids normalizing into 10+ tables for no practical gain at portfolio scale.

**DTOs separate from DB models.** The API never exposes raw `RunRecord`. Mappers translate DB shape → `RunSummary`/`RunDetail` DTOs, preventing internal column leakage and allowing DB schema changes without breaking the frontend contract.

---

## Tech Stack

| Layer | Technology | Why |
|-------|-----------|-----|
| Backend runtime | Python 3.11, FastAPI, Uvicorn | Async-native, fast iteration |
| Orchestration | LangGraph (StateGraph + conditional edges) | State machine with interrupt/resume, checkpoint persistence |
| Browser automation | Playwright (async API) | Reliable cross-browser automation, built-in waits |
| LLM | Claude Haiku 4.5 (Anthropic) | Cost-conscious, low-latency small model — only 3 calls per run |
| Persistence | SQLAlchemy + aiosqlite (SQLite) | Zero-setup, swap to Postgres via connection string |
| Checkpointing | AsyncSqliteSaver (langgraph-checkpoint-sqlite) | Graph pause/resume across HTTP request boundaries |
| Observability | LangSmith | Trace every LLM call, token usage, latency |
| Frontend | Next.js 16, React 19, TypeScript 5 | App Router, server components |
| Styling | Tailwind CSS v4, shadcn/ui, Framer Motion | Rapid premium UI with motion |
| Data fetching | TanStack Query v5 | Cache, refetch, optimistic updates |
| Charts | Recharts | Analytics dashboard visualizations |

---

## API Reference

| Endpoint | Method | Purpose |
|----------|--------|---------|
| `/health` | GET | Liveness check |
| `/run` | POST | Start a new QA run (accepts `user_instruction`, optional `demo_scenario`) |
| `/runs` | GET | List all runs (summary view) |
| `/stats` | GET | Aggregate counts by status |
| `/runs/{run_id}` | GET | Full run detail (plan, results, evidence, report) |
| `/runs/{run_id}/decision` | POST | Submit human review decision (approve / rerun / replan) |
| `/runs/{run_id}/evidence` | GET | Evidence bundle (screenshots, console logs, network logs) |
| `/runs/{run_id}/report` | GET | Structured QA report |
| `/runs/{run_id}/artifacts/{artifact_id}` | GET | Serve a screenshot file |
| `/runs/{run_id}/stream` | GET | Real-time SSE stream of execution events |

---

## Getting Started

### Prerequisites

- Python 3.11+
- Node.js 20+
- An Anthropic API key (planner, failure analyzer, and reporter run on Claude Haiku 4.5)
- A running instance of [FlavorJet](http://localhost:3000) (the target demo app)

### Backend

```bash
cd backend
python -m venv venv
source venv/bin/activate
pip install -r requirements.txt
playwright install chromium

# Create .env (see required variables below)
cp .env.example .env  # or create manually

uvicorn app.main:app --reload --port 8000
```

**Required environment variables** (`.env` in `backend/`):

| Variable | Purpose |
|----------|---------|
| `ANTHROPIC_API_KEY` | Claude API key for the 3 LLM calls (planner, failure analyzer, reporter) |
| `ANTHROPIC_BASE_URL` | Optional — override the API base URL (e.g. for a proxy) |
| `TEST_USERNAME` | FlavorJet test account username |
| `TEST_PASSWORD` | FlavorJet test account password |
| `LANGCHAIN_API_KEY` | LangSmith tracing (optional but recommended) |
| `LANGCHAIN_PROJECT` | LangSmith project name |
| `LANGCHAIN_ENDPOINT` | Optional — LangSmith API endpoint |
| `JIRA_BASE_URL` | Jira instance URL (for ticket creation) |
| `JIRA_EMAIL` | Jira account email |
| `JIRA_API_TOKEN` | Jira API token |
| `JIRA_PROJECT_KEY` | Jira project key |
| `JIRA_ISSUE_TYPE` | Optional — Jira issue type name (defaults to `Bug`) |
| `QA_VISUAL` | Optional — set `true` to run headed with slow-mo, for watching/recording a demo |

### Frontend

```bash
cd frontend
npm install
npm run dev -- -p 3001
# Dashboard available at http://localhost:3001
```

Port `3001` isn't cosmetic — FlavorJet itself runs on `:3000`, and the backend's CORS policy in `main.py` only allows `http://localhost:3001`. Running the dashboard on the default port collides with FlavorJet and live-mode API calls will be CORS-blocked.

**Mock mode (default — no backend required):**

The dashboard ships with `NEXT_PUBLIC_USE_MOCKS=true` by default. This loads 6 scenario fixtures covering pass/fail/pending states, so you can explore the full UI without running the backend or FlavorJet. Set `NEXT_PUBLIC_USE_MOCKS=false` and ensure the backend is running on `:8000` to switch to live mode.

---

## Project Structure

```
backend/
├── app/
│   ├── main.py                 # FastAPI app, CORS, SSE endpoint, lifespan
│   ├── graph.py                # LangGraph state machine wiring
│   ├── service.py              # Run orchestration (start, resume, finalize)
│   ├── llm.py                  # LLM client configuration
│   ├── actions/
│   │   └── flavorjet.py        # 20+ Playwright action functions (the action library)
│   ├── nodes/
│   │   ├── planner.py          # LLM → TestExecutionPlan (structured output)
│   │   ├── executor.py         # Action dispatch, recovery chain, evidence collection
│   │   ├── validator.py        # Rule-based assertion engine (text/URL/element)
│   │   ├── failure_analyzer.py # LLM → root cause analysis
│   │   ├── reporter.py         # LLM → StructuredQAReport
│   │   ├── human_review.py     # LangGraph interrupt() + checkpoint
│   │   ├── jira.py             # Real Jira API (ADF-formatted tickets)
│   │   └── success.py          # Pass-through for green runs
│   ├── execution/
│   │   ├── recovery.py         # Failure classification + cascading recovery strategies
│   │   ├── assertion_engine.py # Assertion evaluation
│   │   ├── action_validation_profiles.py  # Per-action expected outcomes
│   │   ├── screenshot_capture.py
│   │   └── observability.py    # Console/network log capture
│   ├── models/                 # Pydantic schemas, enums, API DTOs
│   ├── persistence/            # SQLAlchemy models, repository, mappers
│   └── streaming/
│       └── event_bus.py        # In-memory asyncio.Queue per run → SSE
└── requirements.txt

frontend/
├── src/
│   ├── app/                    # Next.js App Router pages
│   ├── components/             # UI: timeline, evidence, analytics, layout
│   ├── config/                 # Environment, navigation, data source toggle
│   ├── hooks/                  # Custom React hooks
│   ├── lib/
│   │   ├── api/               # Fetch wrappers for backend endpoints
│   │   ├── mocks/             # 6 scenario fixtures for mock mode
│   │   ├── query/             # TanStack Query keys + hooks
│   │   └── format/            # Display formatters
│   ├── motion/                # Framer Motion variants + transitions
│   └── types/                 # TypeScript type definitions
└── package.json
```

---

## Execution Pipeline Detail

| Stage | What happens | LLM? |
|-------|-------------|------|
| **Planner** | Parses natural-language instruction into a `TestExecutionPlan` — ordered action steps with parameters, flow template keys for assertion resolution | Yes |
| **Executor** | Launches headless Chromium, dispatches each action from the registry, captures screenshots per step, runs per-action validation profiles. On failure, classifies the exception (timeout, element-not-found, stale element, modal-blocked, navigation failure) and retries with the strategy chain mapped to that type — e.g. timeout → wait-and-retry → reload, modal-blocked → dismiss-and-retry | No |
| **Validator** | Evaluates rule-based assertions (text visibility, URL conditions, element presence) against the final page state. Routes to failure path if assertions fail OR if high-severity network errors were captured | No |
| **Failure Analyzer** | Receives failed assertions + execution errors + browser evidence. Produces root cause summary, technical explanation, business impact, severity classification | Yes |
| **QA Reporter** | Generates structured bug report: issue summary, reproduction steps, expected vs actual behavior, recommended fix, evidence summary | Yes |
| **Human Review** | Pauses the graph via `interrupt()`. Run state is checkpointed to SQLite. Resumes on POST to `/runs/{id}/decision`. Supports Approve / Rerun (capped at 1 — each rerun replays the full Playwright flow) / Replan (capped at 2) | No |
| **Jira** | Creates a real Jira ticket with ADF-formatted rich description, severity label, reproduction steps, console errors. Soft-fails gracefully if Jira is unreachable | No |

---

## Known Limitations

- **Single-user only.** SQLite backend with no user/tenant isolation. Designed as a portfolio demo, not a multi-tenant service.
- **No video/trace recording.** Only screenshots are captured. Playwright trace and video recording are architecturally supported but not yet enabled.
- **`count_by_status` loads all rows in Python.** Fine at demo scale; needs SQL `GROUP BY` for production data volumes.
- **Recovery chain is action-agnostic.** Strategies are selected by failure type, not by action context. A smarter system would use action-specific recovery paths.
- **FlavorJet-specific action library.** Actions are hard-coded to one target app. Generalizing to arbitrary apps requires a different action discovery approach.

---

## License

Personal portfolio project. All rights reserved — no license is granted for reuse or redistribution.
