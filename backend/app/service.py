import asyncio
import os
from uuid import uuid4

from dotenv import load_dotenv
from langgraph.types import Command

from app.graph import determine_validation_outcome_route, get_graph
from app.models.api_schemas import RunExecutionStatus
from app.nodes.jira import file_jira_ticket
from app.persistence.mappers import NOT_RESUMABLE_NODES, error_to_finalize, state_to_finalize
from app.persistence.run_repository import (
  claim_for_resume, create_run, finalize_run, get_run, list_active_runs, update_jira_result,
)
from app.streaming.event_bus import create_channel, close_channel

_tasks: set[asyncio.Task] = set()
_jira_in_flight: set[str] = set()

load_dotenv()

# Overall limit for one graph call (start, review decision, retry or replay). 0 turns it off.
RUN_TIMEOUT_SECONDS = float(os.getenv("RUN_TIMEOUT_SECONDS", "600"))


class RunTimeoutError(Exception):
  """The run took longer than RUN_TIMEOUT_SECONDS. The message is shown in the error banner."""


class ResumeNotPossible(Exception):
  """The run cannot continue from a checkpoint; the message says why and is shown to the user."""


class ReplayNotPossible(Exception):
  """The run cannot be replayed from that stage; the message says why and is shown to the user."""


class JiraNotPossible(Exception):
  """A ticket cannot be created for this run now; the message says why and is shown to the user."""


# Per stage: the node the new run starts after, and the saved state it needs from the original run.
REPLAY_STAGES = {
  "execution": ("test_planner", ("active_execution_plan",)),
  "analysis": ("execution_validator", (
    "active_execution_plan", "executed_action_results", "step_verification_results",
    "execution_evidence_bundle", "validation_result",
  )),
}


def _schedule(coro) -> None:
  task = asyncio.create_task(coro)
  _tasks.add(task)
  task.add_done_callback(_tasks.discard)


def _graph_config(run_id: str, trigger: str, demo_scenario: str | None = None) -> dict:
  """Checkpoint thread plus a name, tag and metadata, so the LangSmith trace is easy to find and filter."""
  metadata = {"run_id": run_id, "trigger": trigger}
  if demo_scenario:
    metadata["demo_scenario"] = demo_scenario
  return {"configurable": {"thread_id": run_id}, "run_name": f"qa-run:{trigger}", "tags": [trigger], "metadata": metadata}


async def _invoke(graph, graph_input, config) -> None:
  """Run the graph with an overall time limit. Time spent waiting for a human is not counted, because
  the call returns when the run pauses for review and a decision starts a new call."""
  try:
    async with asyncio.timeout(RUN_TIMEOUT_SECONDS or None) as limit:
      await graph.ainvoke(graph_input, config=config)
  except TimeoutError as error:
    if not limit.expired():
      raise
    raise RunTimeoutError(f"The run took longer than {RUN_TIMEOUT_SECONDS:g}s and was stopped (RUN_TIMEOUT_SECONDS)") from error


async def _run_graph(run_id: str, payload, is_resume: bool, from_checkpoint: bool = False, trigger: str = "start") -> None:
  graph = get_graph()
  config = _graph_config(run_id, trigger, payload.get("demo_scenario") if trigger == "start" and payload else None)
  try:
    if from_checkpoint:
      print(f"[Service] Continuing run {run_id} from its last checkpoint")
      graph_input = None
    elif is_resume:
      print(f"[Service] Resuming run {run_id}")
      graph_input = Command(resume=payload)
    else:
      print(f"[Service] Starting run {run_id}")
      graph_input = {
          "run_id": run_id,
          "user_instruction": payload["user_instruction"],
          "demo_scenario": payload.get("demo_scenario"),
      }
    await _invoke(graph, graph_input, config)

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
    state, failed_node = await _read_failure_context(graph, config)
    try:
      finalize_run(run_id=run_id, **error_to_finalize(state, failed_node, error))
    except Exception as finalize_error:
      print(f"[Service] Run {run_id} failed to finalize after error: {finalize_error}")
    finally:
      close_channel(run_id)


async def _read_failure_context(graph, config) -> tuple[dict | None, str | None]:
  """State checkpointed before the crash, plus the node that was running (LangGraph reports it as `next`)."""
  try:
    snapshot = await graph.aget_state(config)
    return snapshot.values, (snapshot.next[0] if snapshot.next else None)
  except Exception as read_error:
    print(f"[Service] Could not read checkpoint after error: {read_error}")
    return None, None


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
  _schedule(_run_graph(run_id, decision, is_resume=True, trigger="decision"))


async def resume_failed_run(run_id: str) -> None:
  """Continue an ERROR run from its last checkpoint: only the node that stopped, and the ones after it, run again."""
  record = get_run(run_id)
  agent_error = ((record.detail_json or {}).get("agent_error") or {}) if record else {}
  if record is None or record.execution_status != RunExecutionStatus.ERROR.value or not agent_error.get("resumable"):
    raise ResumeNotPossible("Only a run that stopped with a resumable Agent error can be continued.")

  try:
    snapshot = await get_graph().aget_state({"configurable": {"thread_id": run_id}})
  except Exception as error:
    raise ResumeNotPossible(f"The saved checkpoint could not be read: {error}") from error
  if not snapshot.next or snapshot.next[0] in NOT_RESUMABLE_NODES:
    raise ResumeNotPossible("There is no saved checkpoint to continue from.")

  # No await between the claim and the schedule, so a second click sees RUNNING and is refused.
  if not claim_for_resume(run_id):
    raise ResumeNotPossible("This run is already being resumed.")
  create_channel(run_id)
  _schedule(_run_graph(run_id, None, is_resume=True, from_checkpoint=True, trigger="retry"))


async def replay_run(run_id: str, stage: str) -> str:
  """Start a new run from a saved stage of an existing run. The original run is left as it is."""
  record = get_run(run_id)
  if stage not in REPLAY_STAGES:
    raise ReplayNotPossible(f"Unknown replay stage: {stage}")
  if record is None or record.execution_status == RunExecutionStatus.RUNNING.value:
    raise ReplayNotPossible("A run that is still running cannot be replayed.")

  graph = get_graph()
  try:
    saved = (await graph.aget_state({"configurable": {"thread_id": run_id}})).values
  except Exception as error:
    raise ReplayNotPossible(f"The saved state could not be read: {error}") from error

  as_node, keys = REPLAY_STAGES[stage]
  seed = {key: saved[key] for key in ("user_instruction", "demo_scenario", *keys) if saved.get(key) is not None}
  plan = seed.get("active_execution_plan")
  if plan is None or not plan.planned_steps:
    raise ReplayNotPossible("This run has no saved plan to replay.")
  if stage == "analysis" and ("validation_result" not in seed or determine_validation_outcome_route(seed) != "failure_analysis"):
    raise ReplayNotPossible("This run did not fail, so there is nothing to analyze again.")

  new_run_id = f"run_{uuid4().hex[:12]}"
  seed.update(run_id=new_run_id, replayed_from={"run_id": run_id, "stage": stage}, llm_fallbacks=[])
  try:
    await graph.aupdate_state({"configurable": {"thread_id": new_run_id}}, seed, as_node=as_node)
  except Exception as error:
    raise ReplayNotPossible(f"The replay could not be prepared: {error}") from error

  test_name = record.test_name if record.test_name.endswith(" (replay)") else f"{record.test_name} (replay)"
  create_run(run_id=new_run_id, test_name=test_name, user_instruction=record.user_instruction)
  create_channel(new_run_id)
  _schedule(_run_graph(new_run_id, None, is_resume=True, from_checkpoint=True, trigger="replay"))
  return new_run_id


async def retry_jira_ticket(run_id: str) -> dict:
  """Try again to file the Jira ticket of a run whose first attempt failed. The test result is not touched."""
  record = get_run(run_id)
  detail = (record.detail_json or {}) if record else {}
  if record is None or record.jira_issue_key or not detail.get("jira_error"):
    raise JiraNotPossible("Only a run whose Jira ticket could not be created can create it again.")
  # No await between this check and the add, so a second click is refused.
  if run_id in _jira_in_flight:
    raise JiraNotPossible("A ticket is already being created for this run.")
  _jira_in_flight.add(run_id)

  try:
    try:
      saved = (await get_graph().aget_state({"configurable": {"thread_id": run_id}})).values
    except Exception as error:
      raise JiraNotPossible(f"The saved report could not be read: {error}") from error
    if not saved.get("structured_qa_report"):
      raise JiraNotPossible("This run has no saved report to file a ticket from.")

    result = await asyncio.to_thread(file_jira_ticket, saved, run_id)
    update_jira_result(run_id, result["jira_issue_key"], result["jira_issue_url"], result["jira_error"])
    return {"jira_issue_key": result["jira_issue_key"], "jira_error": result["jira_error"]}
  finally:
    _jira_in_flight.discard(run_id)


async def recover_orphaned_runs() -> int:
  """Run once at startup. A RUNNING run can no longer belong to a live task, so it is marked ERROR.
  A PAUSED run is stale too, unless it is waiting at the review step. Nothing is resumed automatically."""
  graph = get_graph()
  recovered = 0
  for record in list_active_runs():
    try:
      try:
        snapshot = await graph.aget_state({"configurable": {"thread_id": record.run_id}})
        state, node = snapshot.values, (snapshot.next[0] if snapshot.next else None)
      except Exception as read_error:
        if record.execution_status == RunExecutionStatus.PAUSED.value:
          continue  # cannot tell whether it is still waiting for a human, so leave it alone
        print(f"[Startup] Could not read the checkpoint of {record.run_id}: {read_error}")
        state, node = None, None

      if record.execution_status == RunExecutionStatus.PAUSED.value and node == "human_review":
        continue  # waiting for a human decision, which survives a restart

      interrupted = InterruptedError("The server stopped while this run was in progress")
      finalize_run(run_id=record.run_id, **error_to_finalize(state, node, interrupted))
      recovered += 1
    except Exception as error:
      print(f"[Startup] Could not recover run {record.run_id}: {error}")

  if recovered:
    print(f"[Startup] Marked {recovered} interrupted run(s) as ERROR; they can be retried from their last checkpoint")
  return recovered
