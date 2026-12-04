from langgraph.checkpoint.serde.jsonplus import JsonPlusSerializer
from langgraph.graph import END, START, StateGraph

from app.models import enums, schemas
from app.models.enums import ExecutionStatus, HumanReviewAction
from app.models.schemas import PlannerInputState, QAAgentRuntimeState
from app.nodes.planner import test_planner_node
from app.nodes.executor import test_executor_node
from app.nodes.validator import execution_validator_node
from app.nodes.failure_analyzer import failure_analysis_node
from app.nodes.reporter import qa_report_generation_node
from app.nodes.human_review import human_review_node
from app.nodes.jira import jira_ticket_creation_node
from app.nodes.success import success_report_generation_node


def checkpoint_types() -> list[tuple[str, str]]:
  """Every enum and model class the saved graph state can hold."""
  return [
    (module.__name__, name)
    for module in (enums, schemas)
    for name, value in vars(module).items()
    if isinstance(value, type) and value.__module__ == module.__name__
  ]


def checkpoint_serializer() -> JsonPlusSerializer:
  """Loads saved runs with the app's own types registered. LangGraph only warns about unregistered types today
  and plans to block them, which would turn saved models into plain dicts and break resume, retry and replay."""
  return JsonPlusSerializer(allowed_msgpack_modules=checkpoint_types())


def determine_validation_outcome_route(state: QAAgentRuntimeState):
  validation_result = state["validation_result"]
  if validation_result.validation_status == ExecutionStatus.FAILED:
    return "failure_analysis"

  evidence_bundle = state.get("execution_evidence_bundle")
  if evidence_bundle:
    has_high_signal = any(
      log.severity.value in ("CRITICAL", "HIGH")
      for log in evidence_bundle.network_logs
    )
    if has_high_signal:
      return "failure_analysis"

  return "success_report_generator"


def determine_human_review_route(state: QAAgentRuntimeState):
  action = state["human_review_decision"].review_action
  if action == HumanReviewAction.APPROVED:
    return "jira_ticket_creator"
  if action == HumanReviewAction.RERUN_EXECUTION:
    # Cap reruns at 1 — if already rerun once, end the run
    if (state.get("rerun_attempt_count") or 0) >= 1:
      return "success_report_generator"
    return "test_executor"
  if action == HumanReviewAction.REPLAN_AND_RERUN:
    return "test_planner"
  raise ValueError("Unsupported human review action")


def build_graph(checkpointer=None):
  builder = StateGraph(QAAgentRuntimeState, input=PlannerInputState)
  builder.add_node("test_planner", test_planner_node)
  builder.add_node("test_executor", test_executor_node)
  builder.add_node("execution_validator", execution_validator_node)
  builder.add_node("failure_analysis", failure_analysis_node)
  builder.add_node("qa_report_generator", qa_report_generation_node)
  builder.add_node("human_review", human_review_node)
  builder.add_node("jira_ticket_creator", jira_ticket_creation_node)
  builder.add_node("success_report_generator", success_report_generation_node)

  builder.add_edge(START, "test_planner")
  builder.add_edge("test_planner", "test_executor")
  builder.add_edge("test_executor", "execution_validator")
  builder.add_conditional_edges("execution_validator", determine_validation_outcome_route)
  builder.add_edge("failure_analysis", "qa_report_generator")
  builder.add_edge("qa_report_generator", "human_review")
  builder.add_conditional_edges("human_review", determine_human_review_route)
  builder.add_edge("jira_ticket_creator", END)
  builder.add_edge("success_report_generator", END)

  return builder.compile(checkpointer=checkpointer)


# Module holder — the API sets a checkpointer-backed graph at startup.
_graph = None


def set_graph(graph) -> None:
  global _graph
  _graph = graph


def get_graph():
  global _graph
  if _graph is None:
    _graph = build_graph()
  return _graph


# Backwards-compat for test_agent.py (no checkpointer — interrupt won't persist here).
qa_agent_graph = build_graph()
