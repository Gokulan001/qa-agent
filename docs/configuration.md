# Configuration

Everything the backend and the dashboard read from the environment. Defaults are chosen so that a fresh clone runs locally with SQLite, a headless browser and no authentication; production settings are opt-in.

**Contents:** [Backend variables](#backend-variables) · [Dashboard variables](#dashboard-variables) · [Live mode and the API key](#live-mode-and-the-api-key) · [Updating dependencies](#updating-dependencies)

---

## Backend variables

Set these in `backend/.env`. Start from [`backend/.env.example`](../backend/.env.example) (`cp .env.example .env`); `.env` files are git-ignored.

### LLM

| Variable | Purpose |
|----------|---------|
| `ANTHROPIC_API_KEY` | **Required.** Claude API key for the LLM calls (planner, failure analyzer, reporter) |
| `ANTHROPIC_BASE_URL` | Optional: override the API base URL (for example a proxy or gateway). Empty = the public API at `https://api.anthropic.com` |
| `LLM_TIMEOUT_SECONDS` | Optional: per-attempt LLM request limit in seconds (default `45`) |
| `LLM_MAX_RETRIES` | Optional: SDK retries for transient LLM errors (timeouts, connection errors, 429, 5xx), default `2` |
| `RUN_TIMEOUT_SECONDS` | Optional: overall limit for one run in seconds, default `600`. A run that takes longer stops as an Agent error that can be retried. `0` turns the limit off |

### Target app and test account

| Variable | Purpose |
|----------|---------|
| `FLAVORJET_URL` | Optional: the FlavorJet to test, for example `https://flavorjet.vercel.app`. Empty = `http://localhost:3000` |
| `TEST_USERNAME` | FlavorJet test account username |
| `TEST_PASSWORD` | FlavorJet test account password |
| `QA_VISUAL` | Optional: set `true` to open a visible browser with slow-mo, for watching or recording a demo. Default is headless |

### Observability

| Variable | Purpose |
|----------|---------|
| `LANGCHAIN_TRACING_V2` | Set to `true` to send traces to LangSmith (needs `LANGCHAIN_API_KEY`) |
| `LANGCHAIN_API_KEY` | LangSmith tracing (optional but recommended) |
| `LANGCHAIN_PROJECT` | LangSmith project name |
| `LANGCHAIN_ENDPOINT` | Optional: LangSmith API endpoint |

### Jira

| Variable | Purpose |
|----------|---------|
| `JIRA_BASE_URL` | Jira instance URL (for ticket creation) |
| `JIRA_EMAIL` | Jira account email |
| `JIRA_API_TOKEN` | Jira API token |
| `JIRA_PROJECT_KEY` | Jira project key |
| `JIRA_ISSUE_TYPE` | Optional: Jira issue type name (defaults to `Bug`) |

### Persistence and storage

| Variable | Purpose |
|----------|---------|
| `DATABASE_URL` | Optional: Postgres connection string (Supabase Session pooler) for run history and checkpoints. Empty = local SQLite files |
| `SUPABASE_URL`, `SUPABASE_SERVICE_KEY`, `SUPABASE_BUCKET` | Optional: private Supabase Storage bucket for screenshots. Empty = local `screenshots/` folder. The service key is server-side only |

### Server and security

| Variable | Purpose |
|----------|---------|
| `CORS_ORIGINS` | Optional: dashboard addresses allowed to call the API, comma separated. Empty = `http://localhost:3001` and `http://127.0.0.1:3001` |
| `QA_API_KEY` | Optional locally, required when deployed: every endpoint except `/health` then needs this value in an `X-API-Key` header. Empty = no authentication (the server prints a warning) |
| `APP_ENV` | Set to `production` in the container. The backend then refuses to start without `QA_API_KEY` and `DATABASE_URL`. The Docker image sets it, so leave it out of `.env`: an empty `APP_ENV=` line passed with `docker run --env-file` replaces the image's value and switches these checks off |
| `INSTANCE_LOCK_WAIT_SECONDS` | Optional: how long a starting backend waits for the previous one on the same Postgres database to stop, default `30`. See [Running more than one instance](deployment.md#running-more-than-one-instance) |

---

## Dashboard variables

Set these in `frontend/.env.local` (see [`frontend/.env.example`](../frontend/.env.example)). `NEXT_PUBLIC_*` values are copied into the browser bundle at build time, so they are never secrets, and a deployed dashboard needs them set **before** `next build` (on Vercel, in the project's environment variables).

| Variable | Purpose |
|----------|---------|
| `NEXT_PUBLIC_USE_MOCKS` | `true` (the default when unset) runs the whole UI on 6 built-in scenario fixtures: no backend, no FlavorJet, no keys. Keep it `true` for a deployed dashboard so it still works while the backend is switched off; the Mock/Live toggle in the top bar switches to live data at any time. Set `false` to start in live mode |
| `NEXT_PUBLIC_API_BASE_URL` | Backend address used in live mode. Default `http://127.0.0.1:8000`. A deployed dashboard needs the backend's `https://` URL |

**Why port 3001.** FlavorJet itself runs on `:3000`, and by default the backend's CORS policy only allows `http://localhost:3001` and `http://127.0.0.1:3001` (set `CORS_ORIGINS` for a deployed dashboard). Running the dashboard on the default port collides with FlavorJet, and live-mode API calls would be CORS-blocked. Start it with `npm run dev -- -p 3001`.

---

## Live mode and the API key

When the backend has `QA_API_KEY` set, the dashboard shows a key icon in the top bar (red until a key is saved). Click it and paste the key; it is kept in that browser's `localStorage` and sent in an `X-API-Key` header, never in a URL. There is deliberately no environment variable for it, because `NEXT_PUBLIC_` values are copied into the public JavaScript. Screenshots and the live progress stream are fetched with the same header (a plain `<img>` or `EventSource` cannot send one).

---

## Updating dependencies

`backend/requirements.txt` lists the packages the app imports, pinned to the versions the tests pass on. `backend/constraints.txt` pins everything else they pull in, so a build next month installs the same code as today. To upgrade:

1. Change the pins in `requirements.txt`.
2. In a clean environment, run `pip install -r requirements.txt`, then `pip freeze > constraints.txt` (keep the two comment lines at its top).
3. Run `pytest`.

The LangGraph packages must be upgraded together (see [Saved runs keep loading across LangGraph upgrades](engineering-decisions.md#saved-runs-keep-loading-across-langgraph-upgrades)). Dependabot is configured for GitHub Actions, npm and the Docker base image but is currently paused, so those are upgraded by hand too; Python is excluded from it on purpose.
