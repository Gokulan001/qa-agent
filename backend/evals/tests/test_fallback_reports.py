"""When the LLM is unavailable the run keeps its test result and continues with a rule-based report."""

from datetime import datetime
from types import SimpleNamespace

import pytest

from app.execution.fallback_reports import MAX_SUMMARY_CHARS, NOTICE, build_fallback_analysis, build_fallback_report_texts
from app.llm import LLMCallError
from app.models.enums import ExecutionStatus, FailureCategory, SeverityLevel
from app.models.schemas import (
    ExecutedActionResult, ExecutionEvidenceBundle, FailureAnalysisReport, NetworkLogArtifact, PlannedActionStep,
    StructuredQAReport, TestExecutionPlan as Plan, TestValidationResult as ValidationResult, ValidationFailure,
)
from app.nodes import failure_analyzer as analyzer_module  # module imports: pytest would collect test_* names
from app.nodes import jira as jira_module
from app.nodes import reporter as reporter_module
from app.nodes.validator import execution_validator_node
from app.persistence.mappers import build_detail_payload, record_to_detail

NOW = datetime(2026, 1, 1)


def _plan() -> Plan:
    step = PlannedActionStep(step_id="step_001", sequence_number=1, action_name="proceed_to_checkout",
                             action_description="Go to checkout", parameters=[], expected_result="Checkout page opens")
    return Plan(plan_id="p1", test_goal="add a burger to cart and proceed to checkout", planned_steps=[step], created_at=NOW)


def _validation(reason: str = "Expected to see 'Place Order button' but it was not found", failed: bool = True) -> ValidationResult:
    failures = [ValidationFailure(assertion_id="place_order_button_visible", failed_step_id="step_003", expected_value="x",
                                  actual_value="None", failure_reason=reason)] if failed else []
    return ValidationResult(validation_status=ExecutionStatus.FAILED if failed else ExecutionStatus.PASSED,
                            passed_assertions=[], failed_assertions=failures, validation_summary="s", validated_at=NOW)


def _step_result(status: ExecutionStatus) -> ExecutedActionResult:
    return ExecutedActionResult(step_id="step_002", action_name="add_item_to_cart", execution_status=status,
                                execution_message="Action failed after recovery attempts", started_at=NOW, completed_at=NOW,
                                retry_attempts=2, error_message="Locator.click: Timeout 10000ms exceeded")


def _evidence(status_code: int | None = None, severity=SeverityLevel.HIGH) -> ExecutionEvidenceBundle:
    logs = [] if status_code is None else [NetworkLogArtifact(
        request_id="r1", step_id="step_003", request_url="http://localhost:3000/checkout", http_method="POST",
        status_code=status_code, timestamp=NOW, severity=severity, action_name="proceed_to_checkout")]
    return ExecutionEvidenceBundle(screenshots=[], console_logs=[], network_logs=logs)


def test_analysis_blames_the_network_when_an_api_failure_was_captured():
    report = build_fallback_analysis(_validation(), [], _evidence(422), SeverityLevel.MEDIUM)

    assert report.failure_category == FailureCategory.NETWORK_FAILURE
    assert report.severity_level == SeverityLevel.MEDIUM
    assert report.failed_step_id == "step_003"
    assert report.root_cause_summary.startswith(NOTICE)
    assert "place_order_button_visible" in report.root_cause_summary
    assert "POST http://localhost:3000/checkout -> 422" in report.technical_explanation
    assert "Not assessed" in report.business_impact


def test_analysis_category_falls_back_to_the_recorded_facts_when_there_is_no_api_failure():
    assertion_only = build_fallback_analysis(_validation(), [], _evidence(), SeverityLevel.MEDIUM)
    step_only = build_fallback_analysis(_validation(failed=False), [_step_result(ExecutionStatus.FAILED)], None, SeverityLevel.MEDIUM)

    assert assertion_only.failure_category == FailureCategory.ASSERTION_FAILURE
    assert step_only.failure_category == FailureCategory.EXECUTION_FAILURE
    assert step_only.failed_step_id == "step_002"
    assert "add_item_to_cart" in step_only.root_cause_summary and "2 recovery attempt(s)" in step_only.technical_explanation


def test_low_severity_network_noise_is_not_reported_as_the_cause():
    report = build_fallback_analysis(_validation(), [], _evidence(404, severity=SeverityLevel.LOW), SeverityLevel.MEDIUM)
    assert report.failure_category == FailureCategory.ASSERTION_FAILURE
    assert "404" not in report.technical_explanation


def test_nothing_recorded_still_gives_a_valid_report():
    report = build_fallback_analysis(_validation(failed=False), [], None, SeverityLevel.LOW)
    assert "no failing check was recorded" in report.root_cause_summary


def test_report_summary_is_short_enough_for_a_jira_title_and_keeps_the_goal():
    texts = build_fallback_report_texts(_plan(), _validation(reason="x" * 1000), [], _evidence(422))

    assert len(texts.issue_summary) <= MAX_SUMMARY_CHARS
    assert texts.issue_summary.startswith("add a burger to cart and proceed to checkout:")
    assert "1 network record(s), 1 high-signal" in texts.evidence_summary
    assert "LLM" in texts.recommended_fix


def _analyzer_state(demo_scenario=None) -> dict:
    return {"run_id": "run_fb", "active_execution_plan": _plan(), "validation_result": _validation(),
            "executed_action_results": [], "execution_evidence_bundle": _evidence(422), "demo_scenario": demo_scenario}


def _ai_analysis() -> FailureAnalysisReport:
    return FailureAnalysisReport(
        analysis_id="a1", root_cause_summary="LLM root cause", technical_explanation="LLM detail", business_impact="LLM impact",
        severity_level=SeverityLevel.LOW, probable_failure_reason="LLM reason", generated_at=NOW,
        failure_category=FailureCategory.UI_RENDER_FAILURE, failed_step_id="step_003", recommended_next_action="LLM action")


def test_analyzer_keeps_the_result_and_records_a_fallback_when_the_ai_call_fails(monkeypatch):
    def boom(prompt, demo_scenario=None):
        raise LLMCallError("failure analyzer could not get an answer from the LLM provider: the request timed out")
    monkeypatch.setattr(analyzer_module, "generate_root_cause_analysis", boom)

    out = analyzer_module.failure_analysis_node(_analyzer_state())

    assert out["failure_analysis_report"].root_cause_summary.startswith(NOTICE)
    assert out["failure_analysis_report"].severity_level == SeverityLevel.MEDIUM  # still the rule-based severity
    assert [f["node"] for f in out["llm_fallbacks"]] == ["failure_analyzer"]
    assert "timed out" in out["llm_fallbacks"][0]["reason"]


def test_analyzer_uses_the_ai_answer_and_records_no_fallback_when_the_call_works(monkeypatch):
    monkeypatch.setattr(analyzer_module, "generate_root_cause_analysis", lambda prompt, demo_scenario=None: _ai_analysis())

    out = analyzer_module.failure_analysis_node(_analyzer_state())

    assert out["failure_analysis_report"].root_cause_summary == "LLM root cause"
    assert out["failure_analysis_report"].severity_level == SeverityLevel.MEDIUM  # severity is always rule-based
    assert out["llm_fallbacks"] == []


def test_bugs_in_our_own_code_are_not_hidden_by_the_fallback(monkeypatch):
    def broken(prompt, demo_scenario=None):
        raise KeyError("a real bug")
    monkeypatch.setattr(analyzer_module, "generate_root_cause_analysis", broken)

    with pytest.raises(KeyError):
        analyzer_module.failure_analysis_node(_analyzer_state())


def test_llm_outage_demo_falls_back_without_calling_the_provider():
    out = analyzer_module.failure_analysis_node(_analyzer_state(demo_scenario="LLM_OUTAGE"))

    assert out["failure_analysis_report"].root_cause_summary.startswith(NOTICE)
    assert out["llm_fallbacks"][0]["node"] == "failure_analyzer"


def _reporter_state(fallbacks, demo_scenario=None) -> dict:
    return {"run_id": "run_fb", "active_execution_plan": _plan(), "validation_result": _validation(),
            "failure_analysis_report": _ai_analysis(), "executed_action_results": [], "execution_evidence_bundle": _evidence(422),
            "llm_fallbacks": fallbacks, "demo_scenario": demo_scenario}


def test_reporter_falls_back_and_adds_to_the_analyzers_fallback_notice(monkeypatch):
    def boom(qa_report_prompt, demo_scenario=None):
        raise LLMCallError("reporter could not get an answer from the LLM provider: the provider reported a server error (HTTP 529)")
    monkeypatch.setattr(reporter_module, "generate_structured_qa_report", boom)
    earlier = [{"node": "failure_analyzer", "reason": "analyzer was also down"}]

    out = reporter_module.qa_report_generation_node(_reporter_state(earlier))

    report = out["structured_qa_report"]
    assert report.issue_summary.startswith("add a burger to cart and proceed to checkout:")
    assert report.severity_level == SeverityLevel.LOW  # taken from the failure analysis, as in the normal path
    assert report.reproduction_steps == ["Go to checkout"] and report.expected_behavior == "Checkout page opens"
    assert [f["node"] for f in out["llm_fallbacks"]] == ["failure_analyzer", "reporter"]


def test_reporter_with_a_working_ai_call_keeps_the_existing_notices_untouched(monkeypatch):
    llm_report = StructuredQAReport(report_id="r1", issue_summary="LLM summary", reproduction_steps=[], expected_behavior="", actual_behavior="",
                                    severity_level=SeverityLevel.LOW, evidence_summary="LLM evidence", recommended_fix="LLM fix", generated_at=NOW)
    monkeypatch.setattr(reporter_module, "generate_structured_qa_report", lambda qa_report_prompt, demo_scenario=None: llm_report)

    out = reporter_module.qa_report_generation_node(_reporter_state([]))

    assert out["structured_qa_report"].issue_summary == "LLM summary"
    assert out["llm_fallbacks"] == []


def test_every_new_pass_starts_without_stale_fallback_notices():
    out = execution_validator_node({"run_id": "run_fb", "step_verification_results": [], "llm_fallbacks": [{"node": "reporter", "reason": "old"}]})
    assert out["llm_fallbacks"] == []


def _record(detail_json):
    return SimpleNamespace(
        run_id="run_x", test_name="t", user_instruction="i", execution_status="PAUSED", review_status="PENDING",
        recovered=False, recovery_count=0, severity=None, jira_issue_key=None, started_at=NOW,
        completed_at=None, duration_ms=None, detail_json=detail_json)


def test_fallback_notices_are_saved_and_exposed_and_old_rows_have_none():
    payload = build_detail_payload({"llm_fallbacks": [{"node": "reporter", "reason": "down"}]})
    assert payload["fallbacks"] == [{"node": "reporter", "reason": "down"}]
    assert build_detail_payload({})["fallbacks"] == []

    assert record_to_detail(_record(payload)).fallbacks[0].node == "reporter"
    assert record_to_detail(_record({"execution_plan": None})).fallbacks == []


def test_jira_tickets_from_a_fallback_report_say_so_and_are_not_labelled_ai_generated():
    report = StructuredQAReport(report_id="r1", issue_summary="s", reproduction_steps=["a"], expected_behavior="e", actual_behavior="a",
                                severity_level=SeverityLevel.MEDIUM, evidence_summary="ev", recommended_fix="f", generated_at=NOW)

    plain = jira_module.build_jira_issue_payload(report)
    rule_based = jira_module.build_jira_issue_payload(report, rule_based=True)
    description = str(jira_module.build_adf_description(report, "run_x", rule_based=True))

    assert "ai-generated" in plain.issue_labels
    assert "ai-generated" not in rule_based.issue_labels and "rule-based-report" in rule_based.issue_labels
    assert "LLM provider was unavailable" in description and "Rule-based fallback" in description
    assert "LLM provider was unavailable" not in str(jira_module.build_adf_description(report, "run_x"))
