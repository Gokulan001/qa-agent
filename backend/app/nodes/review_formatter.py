from app.models.enums import SeverityLevel
from app.models.schemas import (
    ExecutionEvidenceBundle,
    FailureAnalysisReport,
    StructuredQAReport,
    TestValidationResult,
)

_HIGH_CRITICAL = {SeverityLevel.HIGH, SeverityLevel.CRITICAL}
_LINE = "─" * 72
_DLINE = "═" * 72


def render_review_summary(report: StructuredQAReport) -> None:
    print(f"\n{_DLINE}")
    print("  QA AGENT — HUMAN REVIEW REQUIRED")
    print(_DLINE)
    print(f"  Report ID  : {report.report_id}")
    print(f"  Severity   : {report.severity_level.value}")
    print(f"  Generated  : {report.generated_at.strftime('%Y-%m-%d %H:%M:%S')}")

    print("\n┌─ ISSUE SUMMARY " + "─" * 55 + "┐")
    print(f"│  {report.issue_summary}")
    print("└" + "─" * 71 + "┘")

    print("\n┌─ REPRODUCTION STEPS " + "─" * 50 + "┐")
    for i, step in enumerate(report.reproduction_steps, 1):
        print(f"│  {i}. {step}")
    print("└" + "─" * 71 + "┘")

    print("\n┌─ EXPECTED vs ACTUAL " + "─" * 50 + "┐")
    print(f"│  Expected : {report.expected_behavior}")
    print(f"│  Actual   : {report.actual_behavior}")
    print("└" + "─" * 71 + "┘")

    print("\n┌─ RECOMMENDED FIX " + "─" * 52 + "┐")
    print(f"│  {report.recommended_fix}")
    print("└" + "─" * 71 + "┘")


def render_failure_analysis(analysis: FailureAnalysisReport) -> None:
    print("\n┌─ FAILURE ANALYSIS " + "─" * 52 + "┐")
    print(f"│  Category  : {analysis.failure_category.value}")
    print(f"│  Severity  : {analysis.severity_level.value}")
    print("│")
    print(f"│  Root Cause:")
    print(f"│    {analysis.root_cause_summary}")
    print("│")
    print(f"│  Technical Explanation:")
    print(f"│    {analysis.technical_explanation}")
    print("│")
    print(f"│  Business Impact:")
    print(f"│    {analysis.business_impact}")
    print("│")
    print(f"│  Recommended Next Action:")
    print(f"│    {analysis.recommended_next_action}")
    print("└" + "─" * 71 + "┘")


def render_execution_evidence_summary(
    evidence_bundle: ExecutionEvidenceBundle | None,
    validation_result: TestValidationResult,
) -> None:
    print("\n┌─ EVIDENCE " + "─" * 60 + "┐")

    if evidence_bundle is None:
        print("│  No evidence bundle captured.")
        print("└" + "─" * 71 + "┘")
        return

    critical_network = [
        log for log in evidence_bundle.network_logs
        if log.severity in _HIGH_CRITICAL
    ]
    critical_console = [
        log for log in evidence_bundle.console_logs
        if log.severity in _HIGH_CRITICAL
    ]
    has_signal = critical_network or critical_console

    if not has_signal:
        print("│  No high-severity network or console signals captured.")
        print("│")
        print("│  Failed Assertions:")
        for failure in validation_result.failed_assertions:
            print(f"│    [{failure.assertion_id}]")
            print(f"│      Expected : {failure.expected_value}")
            print(f"│      Actual   : {failure.actual_value}")
            print(f"│      Reason   : {failure.failure_reason}")
    else:
        if critical_network:
            print("│  Network Failures (HIGH / CRITICAL):")
            for log in critical_network:
                print(f"│    {log.http_method} {log.request_url} → {log.status_code}  [{log.severity.value}]")

        if critical_console:
            print("│")
            print("│  Console Errors (HIGH / CRITICAL):")
            for log in critical_console:
                print(f"│    {log.message}  [{log.severity.value}]")

    print("│")
    if evidence_bundle.screenshots:
        print(f"│  Screenshots ({len(evidence_bundle.screenshots)} captured):")
        for shot in evidence_bundle.screenshots:
            print(f"│    → {shot.file_path}")
    else:
        print("│  Screenshots: none captured")

    print("└" + "─" * 71 + "┘")


def render_action_menu() -> None:
    print(f"\n{_LINE}")
    print("  REVIEW ACTIONS:")
    print("  [1]  Approve & Create Jira Ticket")
    print("  [2]  Rerun Test  (same plan)")
    print("  [3]  Replan & Rerun  (modify instruction)")
    print(_LINE)
