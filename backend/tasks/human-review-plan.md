# Plan — In-Dashboard Human Review (LangGraph interrupt)

## Problem
Today `human_review_node` calls `input()` (terminal). In the API server there's no stdin, so any
**failing** run reaches human review and hangs → the run sits at RUNNING forever in the dashboard.
Also `POST /run` blocks for the whole run, so the UI can't navigate until it's done.

## Goal
When a run fails and hits human review, the graph **pauses**, the run shows as **Awaiting review**
in the dashboard, the human picks **Approve / Rerun / Replan** in the UI, and the graph **resumes**.
As a bonus this makes `POST /run` non-blocking (instant navigation).

---

## Architecture

### 1. Checkpointer (state survives the pause)
Compile the graph with an `AsyncSqliteSaver` checkpointer (`checkpoints.db`). Every run is invoked
with `config={"configurable": {"thread_id": run_id}}` so its paused state can be resumed later.
- New deps: `langgraph-checkpoint-sqlite`, `aiosqlite`.
- Compile the graph **at startup** (lifespan) with the saver instance, store on `app.state.graph`
  (the saver is an async resource; open it once for the app's lifetime).

### 2. `human_review_node` → `interrupt()` (replaces `input()`)
```python
from langgraph.types import interrupt
# Persist the snapshot + mark PAUSED/PENDING BEFORE interrupting, so a crash
# between pause and persistence can't lose context (GPT tweak #2).
mark_pending(run_id, build_detail_payload(state))   # execution=PAUSED, review=PENDING
decision = interrupt({ "report": structured_qa_report.model_dump(mode="json") })
# graph PAUSES here; `decision` is the value passed on resume
```
On resume, build `HumanReviewDecision` from `decision`; on REPLAN set `user_instruction`.
Routing (APPROVED→jira / RERUN→executor / REPLAN→planner) stays as-is — but bounded (see §6).

### 3. Non-blocking execution (background runner)
- `POST /run`: `create_run(RUNNING)`, **schedule** the graph in a background asyncio task, return
  `run_id` immediately.
- Background runner `ainvoke`s the graph. Two outcomes:
  - **Hits interrupt** → the node already wrote the PAUSED/PENDING snapshot (§2); the runner just
    sees the `__interrupt__`, leaves the run paused, and stops (does NOT finalize).
  - **Runs to completion** (no failure, or after resume) → `finalize_run(...)` as today.
- Track tasks in a module-level set so they aren't garbage-collected.

### 4. Resume endpoint
```
POST /runs/{run_id}/decision   body: { action, comments?, new_instruction? }
```
`action` is the existing `HumanReviewAction` enum (APPROVED / RERUN_EXECUTION / REPLAN_AND_RERUN),
not a free string — shared by FE + BE + resume payload, so no string drift (GPT final tweak).
Schedules a background `ainvoke(Command(resume={...}), config={thread_id: run_id})`. The graph
continues from human review → jira / rerun / replan → completion (or pauses again). On completion
the runner finalizes the run.

### 5. Status model (GPT tweak #1 — don't overload RUNNING)
Add `PAUSED` to `execution_status` so a paused run isn't a lying "RUNNING".
- `execution_status`: `RUNNING | PAUSED | COMPLETED | FAILED`
- `review_status`: `NOT_REQUIRED | PENDING | APPROVED | REJECTED`
- Paused at review → `PAUSED` + `PENDING`. After a decision resumes & completes →
  `COMPLETED`/`FAILED` + `APPROVED`.
- Touches: backend `RunExecutionStatus`, frontend `RunExecutionStatus` type, `StatusPill`
  (a calm "Paused / Awaiting review" tone — amber/violet), and `runVisualStatus`.

### 6. Loop limits — count REAL executions, not decisions (GPT tweaks #3 + final)
Track counts in runtime state (`rerun_attempt_count` exists; add `replan_attempt_count`).
```python
MAX_RERUNS = 3
MAX_REPLANS = 2
```
- **Increment on actual execution, not on the decision:** the **planner** node increments
  `replan_attempt_count` when it runs as a result of REPLAN; the **executor** node increments
  `rerun_attempt_count` when it runs as a result of RERUN. (If planner crashes immediately, you
  haven't burned an attempt on a no-op.)
- **`human_review_node` only CHECKS** the counts: if the human picks RERUN/REPLAN past the cap, it
  overrides the choice to APPROVED (→ terminal) so the graph can never loop forever.

---

## Files to change

**Backend**
- `requirements.txt` — add `langgraph-checkpoint-sqlite`, `aiosqlite`.
- `graph.py` — expose a `build_graph(checkpointer)` factory (compile with checkpointer).
- `main.py` — lifespan opens saver + compiles graph onto `app.state`; `POST /run` becomes
  non-blocking; add `POST /runs/{id}/decision`.
- `service.py` — background runner: run → pause(PENDING)+snapshot OR finalize; `resume_run(...)`.
- `nodes/human_review.py` — swap `input()` flow for `interrupt()` + decision parsing.
- `persistence/run_repository.py` — add `mark_pending(run_id, detail_json)`; reuse `finalize_run`.

**Frontend**
- `types/api.ts` — `ReviewDecisionRequest { action; comments?; new_instruction? }`.
- `lib/query/hooks.ts` — `useReviewMutation(runId)` → POST decision → invalidate run.
- `components/review/ReviewPanel.tsx` — shows when `review_status==='PENDING'`: report summary +
  Approve / Rerun / Replan (+ comments, + new-instruction textarea for Replan).
- `components/runs/RunDetailView.tsx` — render `ReviewPanel` above the timeline when pending.
- `components/primitives/StatusPill.tsx` — "Awaiting review" treatment when pending.
- `lib/mocks/*` — a PENDING fixture (#5 already is) + mock `POST /runs/{id}/decision` that
  transitions the run (approve → APPROVED; rerun/replan → re-run the mock lifecycle).

---

## Sequencing
- **2a — backend core:** checkpointer + interrupt + background run + resume endpoint + persistence.
  Verify via curl: start a failing run → it goes PENDING → POST decision → it resumes & finalizes.
- **2b — frontend:** ReviewPanel + useReviewMutation + pending UI + mock decision handler.
- **2c — polish (optional):** "Needs review" highlight in runs list, a `/reviews` queue page,
  resume-in-flight-runs on server startup.

## Risks / notes
- **Concurrency:** multiple simultaneous runs = multiple browsers. Fine for single-user portfolio.
- **Server restart:** checkpointer preserves paused state, but in-flight tasks don't auto-resume
  (PENDING runs can still be resumed via a decision). Auto-resume is 2c.
- **`test_agent.py`** invokes the graph directly — pass a `thread_id` (or skip the checkpointer in
  that script) so it still works.
- This also fixes the blocking `POST /run` (instant navigation). True step-by-step live streaming of
  the timeline is a *separate* further step (per-node persistence / SSE) — not required for review.

## Recommended next feature (after this lands)
**Real Jira integration** (replace the `QA-101` stub with the Atlassian API: create issue, attach
evidence, store the key). Per GPT: "AI QA Agent + Human Review + real Jira ticket" is very high,
very visible recruiter value — do it before adding more agent autonomy.

---

## Status: APPROVED (with the 3 tweaks above folded in). Ready to implement 2a → 2b → 2c.
