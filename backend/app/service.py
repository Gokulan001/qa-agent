import asyncio
from uuid import uuid4

from langgraph.types import Command

from app.graph import get_graph
from app.persistence.mappers import state_to_finalize
from app.persistence.run_repository import create_run, finalize_run
from app.models.api_schemas import RunExecutionStatus, RunReviewStatus
from app.streaming.event_bus import create_channel, close_channel

_tasks: set[asyncio.Task] = set()


def _schedule(coro) -> None:
  task = asyncio.create_task(coro)
  _tasks.add(task)
  task.add_done_callback(_tasks.discard)


async def _run_graph(run_id: str, payload, is_resume: bool) -> None:
  graph = get_graph()
  config = {"configurable": {"thread_id": run_id}}
  try:
    if is_resume:
      print(f"[Service] Resuming run {run_id}")
      await graph.ainvoke(Command(resume=payload), config=config)
    else:
      print(f"[Service] Starting run {run_id}")
      await graph.ainvoke({
          "run_id": run_id,
          "user_instruction": payload["user_instruction"],
          "demo_scenario": payload.get("demo_scenario"),
      }, config=config)

    snapshot = await graph.aget_state(config)
    if snapshot.next:
      # Paused at interrupt — human_review_node already marked the run PENDING.
      print(f"[Service] Run {run_id} paused at interrupt — skipping finalize")
      close_channel(run_id)
      return
    finalize_run(run_id=run_id, **state_to_finalize(snapshot.values))
    print(f"[Service] Run {run_id} finalized successfully")
    close_channel(run_id)

  except Exception as error:
    import traceback
    print(f"[Service] Run {run_id} execution error: {error}")
    traceback.print_exc()
    close_channel(run_id)
    try:
      finalize_run(
        run_id=run_id,
        execution_status=RunExecutionStatus.FAILED,
        review_status=RunReviewStatus.NOT_REQUIRED,
        recovered=False,
        recovery_count=0,
        severity=None,
        jira_issue_key=None,
        detail_json={"error": str(error), "traceback": traceback.format_exc()},
      )
    except Exception as finalize_error:
      print(f"[Service] Run {run_id} failed to finalize after error: {finalize_error}")


def start_run(user_instruction: str, demo_scenario: str | None = None) -> str:
  """Schedule a run in the background and return its id immediately."""
  run_id = f"run_{uuid4().hex[:12]}"
  create_run(run_id=run_id, test_name=user_instruction[:60], user_instruction=user_instruction)
  create_channel(run_id)  # open SSE channel before scheduling so it exists when nodes publish
  _schedule(_run_graph(run_id, {"user_instruction": user_instruction, "demo_scenario": demo_scenario}, is_resume=False))
  return run_id


def resume_run(run_id: str, decision: dict) -> None:
  """Resume a paused run with the human's decision."""
  create_channel(run_id)  # reopen channel for the resumed execution
  _schedule(_run_graph(run_id, decision, is_resume=True))
