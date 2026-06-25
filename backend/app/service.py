# from uuid import uuid4

# from app.graph import qa_agent_graph
# from app.persistence.mappers import state_to_finalize
# from app.persistence.run_repository import create_run, finalize_run


# async def run_qa_agent(user_instruction: str) -> str:
#     """
#     Full run lifecycle:
#       1. create RUNNING row (run is visible immediately)
#       2. invoke the graph
#       3. derive terminal fields + persist them
#     Returns the run_id so the caller can fetch the result later.
#     """
#     run_id = f"run_{uuid4().hex[:12]}"
#     test_name = user_instruction[:60]

#     # 1. persist at start
#     create_run(
#         run_id=run_id,
#         test_name=test_name,
#         user_instruction=user_instruction,
#     )

#     # 2. run the graph (async — see the async-playwright decision)
#     final_state = await qa_agent_graph.ainvoke({"user_instruction": user_instruction})

#     # (the executor closes its own browser when it finishes)

#     # 3. persist at end
#     fields = state_to_finalize(final_state)
#     finalize_run(run_id=run_id, **fields)

#     return run_id


import asyncio
from uuid import uuid4

from langgraph.types import Command

from app.graph import get_graph
from app.persistence.mappers import state_to_finalize
from app.persistence.run_repository import create_run, finalize_run
from app.models.api_schemas import RunExecutionStatus, RunReviewStatus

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
      await graph.ainvoke(Command(resume=payload), config=config)
    else:
      await graph.ainvoke({
          "run_id": run_id,
          "user_instruction": payload["user_instruction"],
          "demo_scenario": payload.get("demo_scenario"),
      }, config=config)

    snapshot = await graph.aget_state(config)
    if snapshot.next:
      # Paused at interrupt — human_review_node already marked the run PENDING.
      return
    finalize_run(run_id=run_id, **state_to_finalize(snapshot.values))
  except Exception as error:
    import traceback
    print(f"[run {run_id}] execution error: {error}")
    traceback.print_exc()
    # Finalize as FAILED so the FE never gets stuck on loading state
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
      print(f"[run {run_id}] failed to finalize after error: {finalize_error}")


def start_run(user_instruction: str, demo_scenario: str | None = None) -> str:
  """Schedule a run in the background and return its id immediately."""
  run_id = f"run_{uuid4().hex[:12]}"
  create_run(run_id=run_id, test_name=user_instruction[:60], user_instruction=user_instruction)
  _schedule(_run_graph(run_id, {"user_instruction": user_instruction, "demo_scenario": demo_scenario}, is_resume=False))
  return run_id


def resume_run(run_id: str, decision: dict) -> None:
  """Resume a paused run with the human's decision."""
  _schedule(_run_graph(run_id, decision, is_resume=True))
