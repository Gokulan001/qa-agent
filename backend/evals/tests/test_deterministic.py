"""Table-driven tests over datasets/deterministic/*.jsonl. Offline, no LLM, no browser.

known_gap rows are STRICT xfails: when someone fixes the bug the row XPASSes and fails
the suite until the dataset is updated -> the dataset can never silently go stale.
Row shapes are documented in evals/README.md.
"""

from datetime import datetime
from types import SimpleNamespace

import pytest
from playwright.async_api import TimeoutError as PlaywrightTimeoutError

from app.execution.action_validation_profiles import resolve_validation_profile
from app.execution.evidence_classifier import classify_console, classify_network
from app.execution.evidence_normalizer import normalize_execution_evidence
from app.execution.failure_context_builder import build_evidence_context
from app.execution.recovery import FAILURE_RECOVERY_CHAINS, classify_failure
from app.execution.security_sanitizer import sanitize
from app.models.enums import ExecutionStatus, FailureType
from app.models import schemas as S  # module import: pytest would try to collect `TestValidationResult`
from app.nodes.failure_analyzer import determine_failure_severity
from app.nodes.planner import load_supported_assertions, resolve_flow_assertions
from evals.loaders import compile_scenario, load_det
from evals.schemas import FailureScenario
from evals.tests.conftest import gap_param


def rows(name):
    return [gap_param(c, strict=True) for c in load_det(name)]


# Token-shaped fake secrets are built here, not stored in the dataset, so secret scanners never see a literal token in the repo.
FAKE_TOKENS = {"{{GITHUB_TOKEN}}": "ghp_" + "x" * 36, "{{AWS_KEY_ID}}": "AKIA" + "IOSFODNN7EXAMPLE"}


def _fill_tokens(text):
    if not isinstance(text, str):  # sz_null feeds None to sanitize() on purpose
        return text
    for placeholder, token in FAKE_TOKENS.items():
        text = text.replace(placeholder, token)
    assert "{{" not in text, f"unknown placeholder in {text!r}"
    return text


@pytest.mark.parametrize("case", rows("evidence_classifier"))
def test_evidence_classifier(case):
    i = case.input
    got = classify_network(i["status"], i["url"]) if i["kind"] == "network" else classify_console(i["level"])
    assert got.value == case.expected


@pytest.mark.parametrize("case", rows("recovery_classification"))
def test_recovery_classification(case):
    i = case.input
    if i["kind"] == "chain":
        assert [s.value for s in FAILURE_RECOVERY_CHAINS[FailureType(i["failure_type"])]] == case.expected
    else:
        exc = PlaywrightTimeoutError(i["message"]) if i["exc_type"] == "PlaywrightTimeoutError" else Exception(i["message"])
        assert classify_failure(exc).value == case.expected


@pytest.mark.parametrize("case", rows("evidence_context"))
def test_evidence_context(case):
    out = build_evidence_context(compile_scenario(FailureScenario.model_validate(case.input["scenario"]))["evidence_bundle"])
    e = case.expected
    if e.get("equals") is not None:
        assert out == e["equals"]
    if e.get("starts_with"):
        assert out.lstrip().startswith(e["starts_with"]), out
    for s in e.get("contains", []):
        assert s in out, f"missing {s!r} in:\n{out}"
    for s in e.get("not_contains", []):
        assert s not in out, f"unexpected {s!r} in:\n{out}"
    if e.get("max_lines") is not None:
        assert len([ln for ln in out.splitlines() if ln.strip()]) <= e["max_lines"]


@pytest.mark.parametrize("case", rows("sanitizer"))
def test_sanitizer(case):
    out = sanitize(_fill_tokens(case.input["text"]))
    e = case.expected
    if "equals" in e:
        assert out == e["equals"]
    for secret in e.get("not_contains", []):
        assert _fill_tokens(secret) not in out, f"secret {secret!r} survived: {out!r}"
    assert "equals" in e or e.get("not_contains"), "row asserts nothing"


@pytest.mark.parametrize("case", rows("flow_templates"))
def test_flow_templates(case):
    got = resolve_flow_assertions(case.input["flow_template_keys"], load_supported_assertions())
    assert [a.assertion_description.removesuffix(" validation") for a in got] == case.expected["assertion_keys"]


@pytest.mark.parametrize("case", rows("severity"))
def test_failure_severity(case):
    n = case.input["n_failed_assertions"]
    now = datetime(2026, 1, 1)
    vr = S.TestValidationResult(
        validation_status=ExecutionStatus.FAILED,
        passed_assertions=[],
        failed_assertions=[S.ValidationFailure(assertion_id=f"a{i}", failed_step_id="step_001", expected_value="x",
                                             actual_value="y", failure_reason="r") for i in range(n)],
        validation_summary="s", validated_at=now)
    assert determine_failure_severity(vr).value == case.expected


@pytest.mark.parametrize("case", rows("evidence_normalizer"))
def test_evidence_normalizer(case):
    collector = SimpleNamespace(**{k: case.input.get(k, []) for k in
                                   ("console_events", "page_errors", "failed_requests", "failed_responses")})
    b = normalize_execution_evidence(collector)

    def pick(actual: dict, want: dict) -> dict:  # compare only the keys the row states (backward compatible)
        return {k: actual[k] for k in want}

    got_console = [{"message": c.message, "count": c.occurrence_count, "severity": c.severity.value, "step_id": c.step_id,
                    "log_level": c.log_level, "action_name": c.action_name} for c in b.console_logs]
    got_net = [{"url": n.request_url, "status": n.status_code, "count": n.occurrence_count, "severity": n.severity.value,
                "step_id": n.step_id, "action_name": n.action_name, "response_payload": n.response_payload} for n in b.network_logs]
    assert len(got_console) == len(case.expected["console"]) and len(got_net) == len(case.expected["network"])
    assert [pick(g, w) for g, w in zip(got_console, case.expected["console"])] == case.expected["console"]
    assert [pick(g, w) for g, w in zip(got_net, case.expected["network"])] == case.expected["network"]


@pytest.mark.parametrize("case", rows("validation_profiles"))
def test_validation_profiles(case):
    prof = resolve_validation_profile(case.input["action"], case.input["flow_template_keys"])
    got = None if prof is None else [a["assertion_key"] for a in prof["assertions"]]
    assert got == case.expected["assertion_keys"]
