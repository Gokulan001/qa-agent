# QA Agent

**Describe a test in plain English. An AI agent runs it in a real browser, explains what broke, and files the Jira ticket once you approve it.**

[![CI/CD](https://github.com/Gokulan001/qa-agent/actions/workflows/deploy.yml/badge.svg?branch=main)](https://github.com/Gokulan001/qa-agent/actions/workflows/deploy.yml)
![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)
![LangGraph](https://img.shields.io/badge/LangGraph-1C3C3C?logo=langchain&logoColor=white)
![Playwright](https://img.shields.io/badge/Playwright-2EAD33?logo=playwright&logoColor=white)
![Next.js 16](https://img.shields.io/badge/Next.js-16-000000?logo=nextdotjs&logoColor=white)
![Claude Haiku 4.5](https://img.shields.io/badge/Claude-Haiku_4.5-D97757?logo=anthropic&logoColor=white)

**[Live demo](https://qa-agent-seven.vercel.app)** (runs on mock data) · [Architecture](#architecture) · [Evaluation](#evaluation) · [Quick start](#quick-start) · [Docs](#documentation)

<p align="center">
  <a href="docs/images/control-center.png"><img src="docs/images/control-center.png" alt="QA Agent control center: the latest run's pipeline and KPI cards for total runs, pass rate, recovery rate, pending reviews and open Jira tickets" width="900"></a>
  <br>
  <sub>The dashboard on its built-in mock data, which is what the live demo runs on. No backend or API keys needed. Click any screenshot for full size.</sub>
</p>

## Why this exists

Manual QA is slow and inconsistent, and many AI testing tools either generate brittle Playwright code or still need hand-written scripts. QA Agent splits the work differently: the LLM decides **what** to test, from a fixed vocabulary of vetted browser actions, and deterministic Python decides **how**. No generated code ever touches the browser. The output is real artifacts: a structured failure analysis, a QA report and a Jira ticket, behind a human approval gate.

| Constrained by design | Cheap to run | Measured | Fast to verify |
|----------------------|--------------|----------|----------------|
| The LLM picks from **22** vetted actions, and every plan is validated in code before a browser opens | **1** LLM call for a passing run, **3** for a failing one | **226** hand-labelled eval rows. Live scores: planner **94.6%**, analyzer **93.8%**, reporter **100%** | **402** offline tests in seconds, no API key or network |

## From instruction to ticket

The demo target is [FlavorJet](https://github.com/Gokulan001/FlavorJet), a food-ordering web app, so the example is a FlavorJet flow.

> `test valid login and then add shrimp cocktail and update the quantity to 4 and place the order`

1. **Plan** (LLM). The model returns action names with parameters, never code. For this instruction the committed eval run returned 10 steps: `login` → `navigate_to_menu` → `search_menu` → `add_item_to_cart` → … → `place_order`. A validator checks every name and parameter against the action registry before anything runs.
2. **Execute** (Playwright). Each action runs in headless Chromium with console and network capture, plus a screenshot whenever a step or an assertion fails. A failing step is retried with a recovery chain chosen by failure type.
3. **Validate** (rules). Deterministic assertions decide pass or fail. High-severity network errors also route to the failure path.
4. **Analyze and report** (LLM, failures only). The LLM writes the root cause, business impact and recommended fix; severity and reproduction steps are assembled in code.
5. **Human review.** The graph pauses on a checkpoint: approve, rerun the test, or replan with a new instruction.
6. **Ticket.** An approved failure becomes a Jira issue with reproduction steps, expected vs actual behavior, console and network errors, screenshots and the severity. A per-run label lets a retry find the ticket instead of filing another.

## Dashboard

A Next.js 16 / React 19 control center for the whole flow: live progress over server-sent events, a step timeline per run, an evidence explorer (screenshots, console, network), an incident report view, analytics, a command palette (⌘K) and a Mock/Live switch. It is linted, type-checked and built in CI. Try it on the [live demo](https://qa-agent-seven.vercel.app). The screenshots below use its built-in sample data.

<table>
  <tr>
    <td width="50%" valign="top">
      <a href="docs/images/run-timeline.png"><img src="docs/images/run-timeline.png" alt="Run detail: step timeline with a failed step, expected versus actual result and the failed assertion"></a>
      <br><sub><b>Run timeline.</b> Every step with its expected and actual result, the failed assertion, a screenshot and the AI failure analysis.</sub>
    </td>
    <td width="50%" valign="top">
      <a href="docs/images/human-review.png"><img src="docs/images/human-review.png" alt="Human review panel with Rerun test, AI Replan and Approve report actions"></a>
      <br><sub><b>Human review gate.</b> The graph is paused on a checkpoint. Rerun, replan with a new instruction, or approve the report.</sub>
    </td>
  </tr>
  <tr>
    <td width="50%" valign="top">
      <a href="docs/images/incident-report.png"><img src="docs/images/incident-report.png" alt="Incident report with root cause, business impact, recommended action and reproduction steps"></a>
      <br><sub><b>Incident report.</b> Root cause, business impact, recommended action and reproduction steps. Confidence is a simple evidence-based heuristic, not a model score.</sub>
    </td>
    <td width="50%" valign="top">
      <a href="docs/images/new-run-scenarios.png"><img src="docs/images/new-run-scenarios.png" alt="Start a QA run dialog listing built-in failure-mode demo scenarios"></a>
      <br><sub><b>Failure-mode demos.</b> Network failure, self-healing, LLM outage, prompt injection and Jira outage can each be triggered from the New Run dialog.</sub>
    </td>
  </tr>
</table>

## Key design decisions

The reasoning, and the failures behind each one, is in [docs/engineering-decisions.md](docs/engineering-decisions.md).

- **The LLM chooses, code executes.** Plans are action names from a 22-entry registry. A code validator rejects unknown actions, bad parameters and placeholders, sends the plan back once with the exact problems, and stops the run if it is still invalid. [Details](docs/architecture.md#safe-llm-to-automation)
- **An LLM only where judgment is needed.** Planning, root-cause analysis and report writing. Execution, retries, assertions, routing and persistence are deterministic Python.
- **FAILED is not ERROR.** A bug found in the app and a crash of the agent are different outcomes and are counted separately, so an LLM outage never looks like an app bug. [Details](docs/engineering-decisions.md#failed-vs-error)
- **Degrades instead of dying.** If the analyzer or reporter LLM is down, the run keeps its real result and gets a rule-based report. A Jira failure is shown with a retry button that first checks Jira for a ticket that may already exist. [Details](docs/engineering-decisions.md#graceful-degradation)
- **Recoverable by design.** Every node is checkpointed (SQLite locally, Postgres when deployed). A stopped run resumes from the pipeline stage that stopped, a finished run can be replayed from a saved stage, and runs orphaned by a restart are detected at startup. [Details](docs/engineering-decisions.md#crash-recovery)
- **Untrusted text stays data.** Console and network text from the app under test is cleaned and fenced before it reaches a prompt, and severity is set by code, so an injected sentence cannot make the agent run anything outside the 22 vetted actions or change how severe a failure is. [Details](docs/engineering-decisions.md#text-from-the-app-under-test-is-treated-as-data)
- **A human approves before anything is filed.** The graph uses LangGraph `interrupt()`, so a paused run survives restarts.

## Architecture

The pipeline is a LangGraph state machine with conditional routing and a human-in-the-loop interrupt:

```mermaid
flowchart TD
    Start([Instruction]) --> Planner["Planner<br/>LLM call 1"]
    Planner --> Executor["Executor<br/>Playwright actions + recovery"]
    Executor --> Validator["Validator<br/>rule-based assertions"]

    Validator -->|"PASSED"| Success(["Success report"])
    Validator -->|"FAILED or high-severity evidence"| Analyzer["Failure analyzer<br/>LLM call 2"]
    Analyzer --> Reporter["QA reporter<br/>LLM call 3"]
    Reporter --> Review{{"Human review<br/>interrupt + checkpoint"}}

    Review -->|"Approve"| Jira(["Jira ticket"])
    Review -->|"Rerun"| Executor
    Review -->|"Replan"| Planner

    classDef llm fill:#c4b5fd,stroke:#6d28d9,stroke-width:2px,color:#1e1b4b
    classDef code fill:#f3f4f6,stroke:#9ca3af,color:#111827
    class Planner,Analyzer,Reporter llm
    class Start,Executor,Validator,Success,Review,Jira code
```

Violet nodes are the only LLM calls; grey nodes are deterministic code. A passing run makes one call and a failing run makes three. A plan correction or a human-requested replan adds more. Stage details, the HTTP API and the project layout are in [docs/architecture.md](docs/architecture.md).

## Evaluation

The agent uses an LLM only where judgment is needed, and the eval follows the same split: an offline tier for the deterministic code (seconds, no API key) and a live tier that measures the three LLM calls. Claude Haiku 4.5, temperature 0, scored against hand-labelled golden datasets where every row has a written rationale.

| What is measured | Cases | Result |
|------------------|------:|--------|
| Planner: instruction → action plan | 37 (+1 known gap) | **94.6%** |
| Failure analyzer: root cause from evidence | 16 | **93.8%** (100% ignoring the category label) |
| QA reporter: structured bug report | 5 | **100%** |
| Deterministic core: classifier, sanitizer, severity, recovery, flow templates | 168 rows | offline, no key |
| Contracts: planner ↔ executor ↔ validation registries | 42 tests | offline, no key |

- **A regression gate, not a one-off score.** `baseline.json` stores every case's status. A case that passed and now fails is a real failure, and infrastructure errors are never counted as model failures.
- **Measure, find, fix, re-measure.** The eval showed the planner inventing actions (`apply_promo_code`, `delete_account`). Prompt rules and a code validator took it from 70.3% to 94.6%.
- **It doubles as a bug finder.** Known gaps in the agent's own code are pinned as strict expected-failures, so fixing one turns the suite red until its row is updated. See [FINDINGS.md](backend/evals/FINDINGS.md).
- **An advisory LLM judge** flags possibly fabricated facts in analyses. It is validated too (it caught 8 of 8 injected fabrications) and gates nothing: it is a reading aid, not a verdict.
- **Scope.** Labels are single-annotator and were calibrated on one model, so the scores are a regression baseline rather than a held-out benchmark. A held-out slice is next.

Re-score the committed live run with no API cost: `cd backend && python -m evals.rescore`. Full method in [backend/evals/README.md](backend/evals/README.md).

## Tech stack

| Layer | Technology |
|-------|-----------|
| Agent orchestration | LangGraph: `StateGraph`, conditional edges, `interrupt()`, SQLite and Postgres checkpointers |
| LLM | Claude Haiku 4.5 through the Anthropic API, structured output. Small, fast and cheap, because only three calls need judgment |
| Browser automation | Playwright (async API), headless Chromium |
| Backend | Python 3.11, FastAPI, Uvicorn, Pydantic v2, server-sent events |
| Persistence | SQLAlchemy. SQLite locally; Postgres (and Storage for screenshots) on Supabase when configured |
| Observability | LangSmith traces named `qa-run:<trigger>`, with the run id in the trace metadata |
| Integrations | Jira REST API with ADF-formatted tickets |
| Dashboard | Next.js 16 (App Router), React 19, TypeScript, Tailwind CSS v4, shadcn/ui, Framer Motion, TanStack Query v5, Recharts |
| Delivery | Docker, GitHub Actions, AWS ECS Fargate (ARM64) with ECR and SSM Parameter Store, Vercel |

## Quick start

### Try the dashboard (no keys, no backend)

Needs Node.js 20+.

```bash
git clone https://github.com/Gokulan001/qa-agent.git
cd qa-agent/frontend
npm install
npm run dev -- -p 3001    # http://localhost:3001, runs on built-in mock data
```

### Run the whole agent

Needs Python 3.11, Node.js 20+, an Anthropic API key and a [FlavorJet](https://github.com/Gokulan001/FlavorJet) to test: a local one on `:3000`, or a deployed one through `FLAVORJET_URL`.

```bash
cd backend
python -m venv venv && source venv/bin/activate
pip install -r requirements-dev.txt -c constraints.txt
playwright install chromium
cp .env.example .env     # then set ANTHROPIC_API_KEY, TEST_USERNAME, TEST_PASSWORD
uvicorn app.main:app --reload --port 8000
```

Then start the dashboard as above and switch the top-bar toggle from **Mock** to **Live**. `TEST_USERNAME` and `TEST_PASSWORD` belong to an account that exists in the FlavorJet under test. Jira and LangSmith settings are only needed for ticket creation and tracing. Every variable is explained in [docs/configuration.md](docs/configuration.md).

### Run the tests

```bash
cd backend
pytest                           # 402 offline tests in seconds, no API key
pytest -m "llm and not judge"    # live LLM evals, about 2 min, needs a key
```

## Delivery

- **CI on every pull request.** Backend tests, frontend lint and build, and a Docker image build with a smoke test. `main` is branch-protected: a pull request and all three checks are required, for admins too.
- **CD on merge.** The pipeline builds the backend image, smoke-tests that exact image, publishes it to ECR tagged with the commit, and deploys it to ECS Fargate. When a task is running, it waits for `/health` to report the new commit and rolls back if it does not. While the demo service is stopped, a deploy only registers the new version.
- **Production hardening.** Non-root container, secrets from SSM Parameter Store and never baked into the image, `X-API-Key` on every route except `/health`, and a Postgres advisory lock that keeps a second backend from starting on the same database.
- **Near-zero idle cost.** The service sits at zero tasks. `backend/scripts/backend-power.sh start` and `stop` switch it on for a demo.

Setup and runbook: [docs/deployment.md](docs/deployment.md).

## Scope and roadmap

Built as a single-tenant demo: one target app ([FlavorJet](https://github.com/Gokulan001/FlavorJet)), one shared API key and one backend instance. Targeting another app means writing that app's action library.

**Next:** a held-out eval slice, Playwright trace and video capture, and database migrations.

The trade-offs and known gaps are written up in [docs/engineering-decisions.md](docs/engineering-decisions.md#scope-trade-offs-and-known-gaps).

## Documentation

| Page | What is in it |
|------|---------------|
| [Architecture](docs/architecture.md) | Safe LLM-to-automation, pipeline stages, HTTP API, project structure |
| [Engineering decisions](docs/engineering-decisions.md) | The reasoning and failure stories behind the design, checkpoint compatibility across LangGraph upgrades, and scope, trade-offs and known gaps |
| [Configuration](docs/configuration.md) | Backend and dashboard environment variables, updating dependencies |
| [Deployment](docs/deployment.md) | Docker, running more than one instance, CI/CD, AWS and Vercel setup, start and stop |
| [Eval harness](backend/evals/README.md) | Datasets, scorers, judge, baseline and [findings](backend/evals/FINDINGS.md) |

## License

Personal portfolio project. All rights reserved. No license is granted for reuse or redistribution.

Built by [@Gokulan001](https://github.com/Gokulan001).
