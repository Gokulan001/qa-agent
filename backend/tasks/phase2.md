# Phase 2 — Deferred Work

Things intentionally not built yet. Each needs backend changes the read-only dashboard can't fake.

## 1. In-dashboard Human Review (the big one)
- **Need:** LangGraph `interrupt()` + a checkpointer (`SqliteSaver`) so the graph can PAUSE at human review, persist state, and RESUME via `Command(resume=...)` after a decision comes from the UI.
- **Why:** today `human_review_node` blocks on terminal `input()` — a browser can't drive that. The run must pause, surface in the dashboard as PENDING, and resume on an HTTP action.
- **Unlocks:** the "Human Review Center" page (Approve / Rerun / Replan / Create Jira), and real `review_status` = PENDING / APPROVED / REJECTED (today it's naively APPROVED-or-NOT_REQUIRED).
- **Frontend seam ready:** `review_decision` already renders read-only; reserve a `useReviewMutation` + disabled "Review" button.

## 2. Streaming live run progress
- **Need:** SSE or WebSocket from the graph so the UI sees steps as they happen.
- **Why:** `POST /run` currently BLOCKS for the whole run and returns the id only at the end — so live mode can't show a RUNNING→COMPLETED transition (you see the finished run). Mock mode fakes this today.
- **Unlocks:** non-blocking New Run (navigate to a live run view immediately), a truly real-time Agent Activity feed.
- **Frontend seam ready:** polling is isolated in `lib/query/hooks.ts` — swap to SSE there, components untouched.

## 3. jira_issue_key into state
- `jira.py` prints the key but never writes it to state, so `state.get("jira_issue_key")` is always None. Return it from the node + add the field to `QAAgentRuntimeState`.

## 4. Trace + video capture
- Only screenshots are captured. Enable in the executor's `initialize_browser_session`:
  ```python
  context = await browser.new_context(record_video_dir="videos/")
  await context.tracing.start(screenshots=True, snapshots=True)
  ```
  Mapper + frontend already handle trace/video artifacts if present.

## 5. Two-phase optimistic run-start (only if streaming isn't done first)
- Optimistically insert a RUNNING row + discovery-poll `GET /runs` for the backend's pre-inserted row, swap temp→real id. Superseded by streaming (#2) if that lands.
