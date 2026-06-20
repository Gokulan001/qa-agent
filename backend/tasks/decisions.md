# Architecture Decisions Log

Plain-language record of what we chose, what we rejected, and why.

---

## Async Playwright (not sync)
- **Did:** Converted executor + all actions to `async_playwright`.
- **Why:** LangGraph runs nodes inside an asyncio loop. `sync_playwright` crashes when run inside an existing loop (broke on RERUN). Async runs inside the loop fine.
- **Didn't:** Use `nest_asyncio` patch — it's a band-aid, not the real fix.

## Human Review — terminal input (for now)
- **Did:** `input()` in the terminal for the 3 choices (Approve / Rerun / Replan).
- **Why:** Simplest working version for the CLI stage.
- **Didn't:** Build dashboard review yet — needs LangGraph `interrupt()` + checkpointer (Phase 2). A browser can't talk to a blocked terminal `input()`.

## No rerun-count guard
- **Did:** Left `rerun_attempt_count` unused.
- **Why:** A QA lead may legitimately rerun many times. Auto-approving after N reruns is dangerous, not safe. Add a real "block after N" feature later if needed.

## Persistence — SQLite + SQLAlchemy
- **Did:** Single SQLite file (`qa_agent.db`) in `backend/`, via SQLAlchemy ORM.
- **Why:** Zero setup, perfect for portfolio. ORM means swapping to Postgres later is mostly a connection-string change.
- **Didn't:** Postgres / Docker / Redis yet — no portfolio value now, that's Phase 10.

## SQLite local = single-user
- **Note:** Each person running the backend gets their own `qa_agent.db`. Data not shared.
- **Why ok:** Portfolio is single-user demo. Shared multi-user = one hosted backend + one Postgres + `user_id` column. Deferred to production phase.

## Status as String columns (not SQLAlchemy Enum)
- **Did:** Store `execution_status` / `review_status` as plain `String`.
- **Why:** Adding a new status value to a strict DB Enum forces a painful SQLite table rebuild. String = add the value in Python, done. Pydantic enums still validate at the API layer.

## Two-dimension status (not one enum)
- **Did:** Separate `execution_status` (RUNNING/COMPLETED/FAILED) + `review_status` (NOT_REQUIRED/PENDING/APPROVED/REJECTED) + `recovered: bool`.
- **Why:** A run can be FAILED *and* PENDING_REVIEW at once. One combined enum gets messy fast.

## Persist at start + end (not just end)
- **Did:** `create_run()` writes RUNNING before the graph; `finalize_run()` writes terminal status after.
- **Why:** Run shows as "in progress" immediately; a mid-run crash still leaves a visible record.
- **Didn't:** Write after every node (pollutes business nodes). True incremental persistence comes free from the checkpointer in Phase 2.

## Persistence lives in service layer (not nodes)
- **Did:** DB writes happen in the code that wraps `ainvoke`, not inside graph nodes.
- **Why:** Keeps graph nodes pure — no DB coupling in business logic.

## RunRecord = queryable columns + JSON blob
- **Did:** Promote dashboard-filtered fields to real columns; keep the heavy nested tree in `detail_json`.
- **Why:** `/runs` and `/stats` stay fast SQL with no JSON parsing; `/runs/{id}` reads the blob only when needed.
- **Didn't:** Fully normalize into 10 tables — not building TestRail, that's migration pain for no gain.

## DTOs separate from DB models
- **Did:** API returns `RunSummary` / `RunDetail` (DTOs), never the raw `RunRecord`.
- **Why:** Stops leaking internal columns (`id`, debug fields), keeps list endpoints lightweight, lets us rename DB columns without breaking the frontend. A mapper translates DB shape → API shape.

## Repository pattern
- **Did:** All DB access goes through `run_repository.py`.
- **Why:** One place to change queries / swap databases. Rest of app never touches SQLAlchemy directly.

## Skipped LangGraph viz in dashboard
- **Did:** Will link to / screenshot LangSmith instead of rebuilding the execution graph in Angular.
- **Why:** LangSmith already does this. Rebuilding = wasted effort.

---

# Frontend dashboard (Next.js)
- **Built** a premium Next.js 15/16 + Tailwind v4 + shadcn + Framer Motion + TanStack Query dashboard in `frontend/`. Mock-first (`NEXT_PUBLIC_USE_MOCKS`, default true) with 6 scenario fixtures; flip to false + run backend on :8000 for live.
- **CORS added** to `main.py` (allows dashboard origin :3001). Required for the browser app.
- **Recovery seam applied (§9.2).** `_build_detail_payload` now attaches per-step `recovery_attempts` from `executed_action_results`; `StepVerificationResult` gained an optional `recovery_attempts` field. The hero timeline's RecoveryBranch is now real on live data — gap closed.

# Known gaps — revisit later

- **review_status mapping is naive.** `state_to_finalize` sets APPROVED if a decision exists, else NOT_REQUIRED. Works only because RERUN/REPLAN never reach the end (they loop back); only APPROVED → Jira → END finishes a run. When `interrupt()` lands, expand to real PENDING / REJECTED handling.
- **jira_issue_key not in state.** Jira node prints the key but never writes it back to state, so `state.get("jira_issue_key")` is always None. Fix `jira.py` to return it (+ add field to QAAgentRuntimeState).
- **Trace + video not recorded.** Only screenshots are captured. Mapper already handles them if turned on. To enable, in the executor's `initialize_browser_session` when creating the context:
  ```python
  context = await browser.new_context(record_video_dir="videos/")   # video
  await context.tracing.start(screenshots=True, snapshots=True)      # trace
  ```
- **count_by_status loads all rows in Python.** Fine for portfolio scale; push counting into SQL (GROUP BY) if data grows large.
