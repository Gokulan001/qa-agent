from datetime import datetime
import json

from app.streaming.event_bus import publish
from langchain_core.messages import HumanMessage, SystemMessage

from app.llm import llm
from app.models.schemas import (
    FailureAnalysisReport, QAAgentRuntimeState, StructuredQAReport,
    TestExecutionPlan, TestValidationResult,
)


QA_REPORT_SYSTEM_PROMPT = """
You are a senior QA reporting engineer.

Your responsibilities:
- generate structured QA bug reports
- summarize failures clearly
- produce concise reproduction steps
- explain expected vs actual behavior
- avoid hallucinations
- only use provided execution evidence

Return concise and structured QA reports.
"""

def build_qa_report_prompt(execution_plan: TestExecutionPlan, validation_result: TestValidationResult, failure_analysis_report: FailureAnalysisReport):
  return f"""
  Test Goal:
  {execution_plan.test_goal}

  Validation Summary:
  {validation_result.validation_summary}

  Failed Assertions:
  {json.dumps([
    failure.model_dump(mode="json")
    for failure in validation_result.failed_assertions
  ], indent=2)}

  Failure Analysis:
  {failure_analysis_report.model_dump(mode="json")}
  """

def generate_reproduction_steps(execution_plan: TestExecutionPlan):
  return [
    step.action_description
    for step in execution_plan.planned_steps
  ]

def generate_expected_behavior(execution_plan: TestExecutionPlan):
  return "\n".join([
    step.expected_result
    for step in execution_plan.planned_steps
  ])

def generate_actual_behavior(failure_analysis_report: FailureAnalysisReport):
  return failure_analysis_report.technical_explanation

def generate_structured_qa_report(qa_report_prompt: str):
  structure_llm = llm.with_structured_output(StructuredQAReport)

  report_response = structure_llm.invoke([
    SystemMessage(content=QA_REPORT_SYSTEM_PROMPT),
    HumanMessage(content=qa_report_prompt)
  ])

  return report_response

def qa_report_generation_node(state: QAAgentRuntimeState):
    run_id = state["run_id"]
    publish(run_id, {"type": "node_started", "node": "reporter"})

    execution_plan = state["active_execution_plan"]
    validation_result = state["validation_result"]
    failure_analysis_report = state["failure_analysis_report"]

    print("\nStarting QA Report Generation\n")

    qa_report_prompt = build_qa_report_prompt(
        execution_plan=execution_plan,
        validation_result=validation_result,
        failure_analysis_report=failure_analysis_report
    )

    # --- LLM THINKING STREAM (commented out — Anthropic API does not support
    #     thinking + forced tool_choice together; revisit when API supports it) ---
    # from app.streaming.llm_streamer import stream_and_invoke
    # generated_report, _ = await stream_and_invoke(
    #     run_id=run_id,
    #     node_name="reporter",
    #     messages=[SystemMessage(content=QA_REPORT_SYSTEM_PROMPT), HumanMessage(content=qa_report_prompt)],
    #     schema_class=StructuredQAReport,
    # )
    generated_report = generate_structured_qa_report(qa_report_prompt=qa_report_prompt)

    reproduction_steps = generate_reproduction_steps(execution_plan=execution_plan)
    expected_behavior = generate_expected_behavior(execution_plan=execution_plan)
    actual_behavior = generate_actual_behavior(failure_analysis_report=failure_analysis_report)

    structured_qa_report = StructuredQAReport(
        report_id=generated_report.report_id,
        issue_summary=generated_report.issue_summary,
        reproduction_steps=reproduction_steps,
        expected_behavior=expected_behavior,
        actual_behavior=actual_behavior,
        severity_level=failure_analysis_report.severity_level,
        evidence_summary=generated_report.evidence_summary,
        recommended_fix=generated_report.recommended_fix,
        generated_at=datetime.now()
    )

    output = {"structured_qa_report": structured_qa_report.model_dump(mode="json")}
    print(f"qa report generation node output: {json.dumps(output, indent=2)}")

    publish(run_id, {"type": "node_finished", "node": "reporter"})
    return {
        "structured_qa_report": structured_qa_report,
        "updated_at": datetime.now(),
    }
