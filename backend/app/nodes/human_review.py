from datetime import datetime

from app.streaming.event_bus import publish
from langgraph.types import interrupt

from app.models.enums import HumanReviewAction
from app.models.schemas import HumanReviewDecision, QAAgentRuntimeState
from app.persistence.mappers import build_detail_payload, count_recovery_attempts
from app.persistence.run_repository import mark_pending

MAX_RERUNS = 1
MAX_REPLANS = 2


def human_review_node(state: QAAgentRuntimeState, config):
  publish(state["run_id"], {"type": "node_started", "node": "human_review"})

  run_id = config["configurable"]["thread_id"]

  # Persist a snapshot + mark PAUSED/PENDING BEFORE interrupting (idempotent on resume).
  mark_pending(run_id, build_detail_payload(state), count_recovery_attempts(state))

  decision = interrupt({
    "report": state["structured_qa_report"].model_dump(mode="json"),
  })

  action = HumanReviewAction(decision["action"])
  comments = decision.get("comments") or ""
  new_instruction = decision.get("new_instruction")

  # Loop limits live here and nowhere else. Counts are incremented by the planner and executor on real execution.
  # A rerun or replan requested past its limit is treated as an approval.
  rerun_count = state.get("rerun_attempt_count", 0) or 0
  replan_count = state.get("replan_attempt_count", 0) or 0
  if action == HumanReviewAction.RERUN_EXECUTION and rerun_count >= MAX_RERUNS:
    action = HumanReviewAction.APPROVED
  elif action == HumanReviewAction.REPLAN_AND_RERUN and replan_count >= MAX_REPLANS:
    action = HumanReviewAction.APPROVED

  output = {
    "human_review_decision": HumanReviewDecision(
      review_action=action,
      reviewer_comments=comments,
      rerun_required=action != HumanReviewAction.APPROVED,
      rerun_scope=None,
      submitted_at=datetime.now(),
    ),
    "updated_at": datetime.now(),
  }
  if action == HumanReviewAction.REPLAN_AND_RERUN and new_instruction:
    output["user_instruction"] = new_instruction
  
  publish(state["run_id"], {"type": "node_finished", "node": "human_review"})
  return output
