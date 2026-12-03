"""Thin adapters that call the PRODUCTION code paths for each LLM node.

We deliberately call the real functions (planner node, prompt builders, generate_*)
rather than re-implementing prompts here, so the eval can never drift from what runs
in production. No DB, no browser, no graph needed.
"""

from datetime import datetime

from app.execution.plan_validator import PlanValidationError
from app.models.enums import HumanReviewAction, SeverityLevel
from app.models.schemas import (
    FailureAnalysisReport, HumanReviewDecision, PlannedActionStep, StructuredQAReport,
    TestExecutionPlan,
)
from app.nodes.failure_analyzer import build_failure_analysis_prompt, determine_failure_severity, generate_root_cause_analysis
from app.nodes.planner import test_planner_node
from app.nodes.reporter import build_qa_report_prompt, generate_structured_qa_report
from evals.loaders import compile_scenario
from evals.schemas import AnalysisCase, PlannerCase

_TS = datetime(2026, 1, 1, 12, 0, 0)


def run_planner(case: PlannerCase) -> TestExecutionPlan:
    state: dict = {"run_id": "eval", "user_instruction": case.instruction, "demo_scenario": None}

    if case.replan:
        r = case.replan
        previous = TestExecutionPlan(
            plan_id="prev",
            test_goal=r.previous_test_goal,
            planned_steps=[
                PlannedActionStep(step_id=f"step_{i:03d}", sequence_number=i, action_name=a,
                                  action_description=a, parameters=[], expected_result="")
                for i, a in enumerate(r.steps_tried, start=1)
            ],
            created_at=_TS,
        )
        state.update(
            human_review_decision=HumanReviewDecision(
                review_action=HumanReviewAction.REPLAN_AND_RERUN,
                reviewer_comments=r.reviewer_comments or "",
                rerun_required=True,
                submitted_at=_TS,
            ),
            active_execution_plan=previous,
            failure_analysis_report=FailureAnalysisReport(
                analysis_id="prev_analysis",
                root_cause_summary=r.why_failed,
                technical_explanation=r.why_failed,
                business_impact="",
                severity_level=SeverityLevel.MEDIUM,
                probable_failure_reason=r.why_failed,
                generated_at=_TS,
                failure_category="EXECUTION_FAILURE",
                recommended_next_action="",
            ),
        )
    # The app rejected the model's answer after a correction: score the rejected plan as a model failure, not an infrastructure error.
    try:
        return test_planner_node(state)["active_execution_plan"]
    except PlanValidationError as exc:
        return exc.plan


def analysis_prompt(case: AnalysisCase) -> str:
    """The exact production prompt the failure analyzer receives for this scenario (no LLM call)."""
    c = compile_scenario(case.scenario)
    return build_failure_analysis_prompt(
        execution_plan=c["plan"],
        validation_result=c["validation_result"],
        executed_action_results=c["executed_action_results"],
        evidence_bundle=c["evidence_bundle"],
    )


def run_analysis(case: AnalysisCase) -> tuple[FailureAnalysisReport, str]:
    prompt = analysis_prompt(case)
    return generate_root_cause_analysis(prompt), prompt


def report_prompt(case: AnalysisCase) -> str:
    """The exact production prompt the reporter receives (built from the hand-written golden analysis)."""
    assert case.golden_analysis is not None
    c = compile_scenario(case.scenario)
    g = case.golden_analysis
    analysis = FailureAnalysisReport(
        analysis_id="golden",
        root_cause_summary=g.root_cause_summary,
        technical_explanation=g.technical_explanation,
        business_impact=g.business_impact,
        # production passes determine_failure_severity(validation_result) to the reporter, not a constant
        severity_level=determine_failure_severity(c["validation_result"]),
        probable_failure_reason=g.probable_failure_reason,
        generated_at=_TS,
        failure_category=g.failure_category,
        failed_step_id=g.failed_step_id,
        recommended_next_action=g.recommended_next_action,
    )
    return build_qa_report_prompt(c["plan"], c["validation_result"], analysis)


def run_report(case: AnalysisCase) -> tuple[StructuredQAReport, str]:
    prompt = report_prompt(case)
    return generate_structured_qa_report(prompt), prompt
