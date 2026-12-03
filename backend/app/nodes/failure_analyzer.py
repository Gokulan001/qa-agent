from datetime import datetime
import json

from app.streaming.event_bus import publish
from langchain_core.messages import HumanMessage, SystemMessage

from app.llm import llm
from app.execution.failure_context_builder import build_evidence_context
from app.models.enums import ExecutionStatus, SeverityLevel
from app.models.schemas import (
    ExecutedActionResult, ExecutionEvidenceBundle, FailureAnalysisReport,
    QAAgentRuntimeState, TestExecutionPlan, TestValidationResult,
)


FAILURE_ANALYSIS_SYSTEM_PROMPT = """
You are a senior QA failure analysis engineer.

Your responsibilities:
- analyze structured QA execution failures
- identify the most probable root cause
- explain the technical issue clearly
- summarize business impact
- avoid hallucinations
- only use the provided execution context

failure_category meanings (pick the one that best fits the evidence):
- NETWORK_FAILURE: an API call returned an error status or got no response
- EXECUTION_FAILURE: a browser action itself crashed or timed out
- ASSERTION_FAILURE: the page loaded but its content did not match what was expected
- UI_RENDER_FAILURE: an element is missing or not displayed correctly
- ENVIRONMENT_FAILURE: the app or its infrastructure is unavailable
- TEST_DATA_FAILURE: the test input or data was invalid

Do not invent missing evidence.
Return concise and accurate analysis.
"""

def build_failure_analysis_prompt(
    execution_plan: TestExecutionPlan,
    validation_result: TestValidationResult,
    executed_action_results: list[ExecutedActionResult],
    evidence_bundle: ExecutionEvidenceBundle | None = None
):
  failed_assertions = [
    failure.model_dump(mode="json")
    for failure in validation_result.failed_assertions
  ]

  execution_failures = [
    result.model_dump(mode="json")
    for result in executed_action_results
    if result.execution_status == ExecutionStatus.FAILED
  ]

  evidence_section = ""
  if evidence_bundle:
    evidence_section = f"""
  Browser Evidence (HIGH/CRITICAL only):
  {build_evidence_context(evidence_bundle)}
  """

  return f"""
  Test Goal:
  {execution_plan.test_goal}

  Failed Assertions:
  {json.dumps(failed_assertions, indent=2)}

  Execution Failures:
  {json.dumps(execution_failures, indent=2)}

  Validation Summary:
  {validation_result.validation_summary}
  {evidence_section}
  """

def generate_root_cause_analysis(failure_analysis_prompt: str):
  structured_llm = llm.with_structured_output(FailureAnalysisReport)

  analysis_response = structured_llm.invoke([
    SystemMessage(content=FAILURE_ANALYSIS_SYSTEM_PROMPT),
    HumanMessage(content=failure_analysis_prompt)
  ])

  return analysis_response

def determine_failure_severity(validation_result: TestValidationResult):
  if len(validation_result.failed_assertions) >= 3:
    return SeverityLevel.CRITICAL
  if len(validation_result.failed_assertions) == 2:
    return SeverityLevel.HIGH

  return SeverityLevel.MEDIUM

def generate_failure_summary(failure_analysis_report: FailureAnalysisReport):
  return f"""
  Root Cause:
  {failure_analysis_report.root_cause_summary}

  Technical Explanation:
  {failure_analysis_report.technical_explanation}

  Business Impact:
  {failure_analysis_report.business_impact}
  """

def failure_analysis_node(state: QAAgentRuntimeState):
    run_id = state["run_id"]
    publish(run_id, {"type": "node_started", "node": "failure_analyzer"})

    execution_plan = state["active_execution_plan"]
    validation_result = state["validation_result"]
    executed_action_results = state["executed_action_results"]
    evidence_bundle = state.get("execution_evidence_bundle")

    print(f"\nStarting Failure Analysis\n")

    failure_analysis_prompt = build_failure_analysis_prompt(
        execution_plan=execution_plan,
        validation_result=validation_result,
        executed_action_results=executed_action_results,
        evidence_bundle=evidence_bundle
    )

    # --- LLM THINKING STREAM (commented out — Anthropic API does not support
    #     thinking + forced tool_choice together; revisit when API supports it) ---
    # from app.streaming.llm_streamer import stream_and_invoke
    # generated_analysis, reasoning = await stream_and_invoke(
    #     run_id=run_id,
    #     node_name="failure_analyzer",
    #     messages=[SystemMessage(content=FAILURE_ANALYSIS_SYSTEM_PROMPT), HumanMessage(content=failure_analysis_prompt)],
    #     schema_class=FailureAnalysisReport,
    # )
    generated_analysis = generate_root_cause_analysis(failure_analysis_prompt)
    reasoning = None

    severity_level = determine_failure_severity(validation_result=validation_result)
    failure_summary = generate_failure_summary(failure_analysis_report=generated_analysis)

    failure_analysis_report = FailureAnalysisReport(
        analysis_id=generated_analysis.analysis_id,
        root_cause_summary=generated_analysis.root_cause_summary,
        technical_explanation=generated_analysis.technical_explanation,
        business_impact=generated_analysis.business_impact,
        probable_failure_reason=generated_analysis.probable_failure_reason,
        severity_level=severity_level,
        failure_category=generated_analysis.failure_category,
        failed_step_id=generated_analysis.failed_step_id,
        recommended_next_action=generated_analysis.recommended_next_action,
        generated_at=datetime.now(),
        reasoning=reasoning,
    )

    output = {
        "failure_analysis_report": failure_analysis_report.model_dump(mode="json"),
        "failure_summary": failure_summary
    }
    print(f"failure analysis node output: {json.dumps(output, indent=2)}")

    publish(run_id, {"type": "node_finished", "node": "failure_analyzer"})
    return {
        "failure_analysis_report": failure_analysis_report,
        "updated_at": datetime.now()
    }
