# from datetime import datetime

# from app.models.enums import HumanReviewAction
# from app.models.schemas import (
#     HumanReviewDecision,
#     QAAgentRuntimeState,
# )
# from app.nodes.review_formatter import (
#     render_action_menu,
#     render_execution_evidence_summary,
#     render_failure_analysis,
#     render_review_summary,
# )

# _ACTION_MAP = {
#     "1": HumanReviewAction.APPROVED,
#     "2": HumanReviewAction.RERUN_EXECUTION,
#     "3": HumanReviewAction.REPLAN_AND_RERUN,
# }


# def request_human_review(state: QAAgentRuntimeState) -> None:
#     render_review_summary(state["structured_qa_report"])
#     render_failure_analysis(state["failure_analysis_report"])
#     render_execution_evidence_summary(
#         state.get("execution_evidence_bundle"),
#         state["validation_result"],
#     )
#     render_action_menu()


# def prompt_for_action() -> HumanReviewAction:
#     while True:
#         choice = input("\n  Enter choice [1 / 2 / 3]: ").strip()
#         if choice in _ACTION_MAP:
#             return _ACTION_MAP[choice]
#         print("  Invalid choice. Enter 1, 2, or 3.")


# def prompt_for_reviewer_comments() -> str:
#     return input("  Reviewer comments (press Enter to skip): ").strip()


# def prompt_for_modified_instruction(current_instruction: str) -> str:
#     print(f"\n  Current instruction:\n    {current_instruction}")
#     new_instruction = input("  Enter modified instruction: ").strip()
#     return new_instruction if new_instruction else current_instruction


# def human_review_node(state: QAAgentRuntimeState):
#     request_human_review(state)

#     action = prompt_for_action()
#     comments = prompt_for_reviewer_comments()

#     updated_instruction = state["user_instruction"]
#     if action == HumanReviewAction.REPLAN_AND_RERUN:
#         updated_instruction = prompt_for_modified_instruction(state["user_instruction"])

#     human_review_decision = HumanReviewDecision(
#         review_action=action,
#         reviewer_comments=comments,
#         rerun_required=action != HumanReviewAction.APPROVED,
#         rerun_scope=None,
#         submitted_at=datetime.now(),
#     )

#     return {
#         "human_review_decision": human_review_decision,
#         "user_instruction": updated_instruction,
#         "updated_at": datetime.now(),
#     }


from datetime import datetime

from langgraph.types import interrupt

from app.models.enums import HumanReviewAction
from app.models.schemas import HumanReviewDecision, QAAgentRuntimeState
from app.persistence.mappers import build_detail_payload
from app.persistence.run_repository import mark_pending

MAX_RERUNS = 3
MAX_REPLANS = 2


def human_review_node(state: QAAgentRuntimeState, config):
  run_id = config["configurable"]["thread_id"]

  # Persist a snapshot + mark PAUSED/PENDING BEFORE interrupting (idempotent on resume).
  mark_pending(run_id, build_detail_payload(state))

  decision = interrupt({
    "report": state["structured_qa_report"].model_dump(mode="json"),
  })

  action = HumanReviewAction(decision["action"])
  comments = decision.get("comments") or ""
  new_instruction = decision.get("new_instruction")

  # Loop limits — counts are incremented by planner/executor on real execution.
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
  return output
