"""Rule-based failure analysis and QA report, used when the LLM is unavailable.

They only restate facts the run recorded: failed checks, failed steps and captured API failures.
"""

from datetime import datetime
from typing import NamedTuple
from uuid import uuid4

from app.execution.failure_context_builder import HIGH_SIGNAL_SEVERITIES, build_evidence_context
from app.models.enums import ExecutionStatus, FailureCategory, SeverityLevel
from app.models.schemas import (
    ExecutedActionResult, ExecutionEvidenceBundle, FailureAnalysisReport,
    TestExecutionPlan, TestValidationResult,
)

NOTICE = "Rule-based summary (LLM analysis was unavailable): "
MAX_SUMMARY_CHARS = 200  # the report summary becomes the Jira title, which Jira caps at 255
MAX_FINDINGS = 10

_PROBABLE_REASON = {
    FailureCategory.NETWORK_FAILURE: "An API call returned an error status or got no response while the test ran.",
    FailureCategory.EXECUTION_FAILURE: "A browser action failed even after the recovery attempts.",
    FailureCategory.ASSERTION_FAILURE: "The page loaded, but a check on its content did not hold.",
}


class ReportTexts(NamedTuple):
    """The QA-report fields the LLM normally writes; the reporter node fills in the rest deterministically."""
    report_id: str
    issue_summary: str
    evidence_summary: str
    recommended_fix: str


def _clip(text: str, limit: int) -> str:
    text = " ".join(text.split())
    return text if len(text) <= limit else text[: limit - 1].rstrip() + "…"


def _failed_steps(executed_action_results: list[ExecutedActionResult]) -> list[ExecutedActionResult]:
    return [result for result in executed_action_results if result.execution_status == ExecutionStatus.FAILED]


def _high_signal_network(evidence_bundle: ExecutionEvidenceBundle | None) -> list:
    if evidence_bundle is None:
        return []
    return [log for log in evidence_bundle.network_logs if log.severity in HIGH_SIGNAL_SEVERITIES]


def _findings(
    validation_result: TestValidationResult,
    executed_action_results: list[ExecutedActionResult],
    evidence_bundle: ExecutionEvidenceBundle | None,
) -> list[str]:
    """Plain-sentence facts the run recorded, most important first."""
    findings = [
        f"Check '{failure.assertion_id}' failed at {failure.failed_step_id}: {_clip(failure.failure_reason or 'condition not met', 160)}"
        for failure in validation_result.failed_assertions
    ]
    for step in _failed_steps(executed_action_results):
        reason = _clip(step.error_message or step.execution_message, 160)
        findings.append(f"Step {step.step_id} ({step.action_name}) failed after {step.retry_attempts} recovery attempt(s): {reason}")

    seen = set()
    for log in _high_signal_network(evidence_bundle):
        key = (log.http_method, log.request_url, log.status_code)
        if key in seen:
            continue
        seen.add(key)
        status = log.status_code if log.status_code > 0 else "no response"
        findings.append(f"API failure captured: {log.http_method} {log.request_url} -> {status}")

    return findings or ["The run was flagged for analysis but no failing check was recorded."]


def build_fallback_analysis(
    validation_result: TestValidationResult,
    executed_action_results: list[ExecutedActionResult],
    evidence_bundle: ExecutionEvidenceBundle | None,
    severity_level: SeverityLevel,
) -> FailureAnalysisReport:
    findings = _findings(validation_result, executed_action_results, evidence_bundle)
    failed_steps = _failed_steps(executed_action_results)

    if _high_signal_network(evidence_bundle):
        category = FailureCategory.NETWORK_FAILURE
    elif failed_steps:
        category = FailureCategory.EXECUTION_FAILURE
    else:
        category = FailureCategory.ASSERTION_FAILURE

    if validation_result.failed_assertions:
        failed_step_id = validation_result.failed_assertions[0].failed_step_id
    else:
        failed_step_id = failed_steps[0].step_id if failed_steps else None

    explanation = findings[:MAX_FINDINGS]
    if evidence_bundle is not None:
        explanation += ["", "Browser evidence (HIGH/CRITICAL only):", build_evidence_context(evidence_bundle)]

    return FailureAnalysisReport(
        analysis_id=f"analysis_{uuid4().hex[:8]}",
        root_cause_summary=_clip(NOTICE + " ".join(findings[:2]), 400),
        technical_explanation="\n".join(explanation),
        business_impact="Not assessed: LLM analysis was unavailable.",
        severity_level=severity_level,
        probable_failure_reason=_PROBABLE_REASON[category],
        generated_at=datetime.now(),
        failure_category=category,
        failed_step_id=failed_step_id,
        recommended_next_action="Review the captured evidence yourself, or rerun the test to get an LLM analysis once the provider is back.",
    )


def build_fallback_report_texts(
    execution_plan: TestExecutionPlan,
    validation_result: TestValidationResult,
    executed_action_results: list[ExecutedActionResult],
    evidence_bundle: ExecutionEvidenceBundle | None,
) -> ReportTexts:
    findings = _findings(validation_result, executed_action_results, evidence_bundle)

    if evidence_bundle is None:
        evidence_summary = "No browser evidence was captured."
    else:
        high_console = sum(1 for log in evidence_bundle.console_logs if log.severity in HIGH_SIGNAL_SEVERITIES)
        evidence_summary = (
            f"{len(evidence_bundle.screenshots)} screenshot(s); "
            f"{len(evidence_bundle.console_logs)} console message(s), {high_console} high-signal; "
            f"{len(evidence_bundle.network_logs)} network record(s), {len(_high_signal_network(evidence_bundle))} high-signal."
        )

    return ReportTexts(
        report_id=f"report_{uuid4().hex[:8]}",
        issue_summary=_clip(f"{execution_plan.test_goal}: {findings[0]}", MAX_SUMMARY_CHARS),
        evidence_summary=evidence_summary + " (Rule-based summary: LLM was unavailable.)",
        recommended_fix="Not determined automatically (LLM unavailable). Investigate the failing step and the captured evidence.",
    )
