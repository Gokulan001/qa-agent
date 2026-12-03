"""Offline tests for the suite engine with a FAKE LLM and a fake clock: no network, no key, no real sleeping.
They pin the ERROR ACCOUNTING contract (see engine.py): an infrastructure/scorer failure is never a model pass or fail,
never aborts the suite, and is surfaced."""

from datetime import datetime, timedelta, timezone

import pytest

from app.models.schemas import PlannedActionStep, TestExecutionPlan as Plan
from evals import engine
from evals.engine import CaseResult, RunOutcome, summarize, with_retry
from evals.schemas import PlannerCase


class FakeTime:
    def __init__(self):
        self.slept: list[float] = []

    def sleep(self, s):
        self.slept.append(s)


@pytest.fixture(autouse=True)
def fake_time(monkeypatch):
    ft = FakeTime()
    monkeypatch.setattr(engine, "time", type("T", (), {"sleep": staticmethod(ft.sleep), "time": staticmethod(lambda: 0.0)}))
    return ft


def _plan(actions=("view_cart",)):
    return Plan(plan_id="p", test_goal="g", flow_template_keys=[], created_at=datetime(2026, 1, 1),
                planned_steps=[PlannedActionStep(step_id=f"s{i}", sequence_number=i, action_name=a, action_description="", expected_result="", parameters=[])
                               for i, a in enumerate(actions, 1)])


def _case(cid="c1"):
    return PlannerCase.model_validate({"id": cid, "rationale": "engine test case", "instruction": "x", "expected": {"steps": [{"action": "view_cart"}]}})


# ---- retry classification --------------------------------------------------------------------------------------

def test_rate_limits_are_retryable_but_unrelated_numbers_are_not():
    assert engine.is_retryable(Exception("Error code: 429 - Rate limit exceeded"))
    assert engine.is_retryable(Exception("Error code: 529 overloaded_error"))
    e = Exception("x"); e.status_code = 429
    assert engine.is_retryable(e)
    assert not engine.is_retryable(ValueError("ran out after 142900 tokens"))   # '429' only as a substring
    assert not engine.is_retryable(ValueError("request id req_0142901"))


def test_retry_waits_until_the_stated_reset_time_then_succeeds(fake_time):
    reset = (datetime.now(timezone.utc) + timedelta(seconds=3)).strftime("%Y-%m-%d %H:%M:%S")
    calls = []

    def flaky():
        calls.append(1)
        if len(calls) == 1:
            raise Exception(f"Error code: 429 - Limit resets at: {reset} UTC")
        return "ok"

    assert with_retry(flaky) == "ok" and len(calls) == 2 and 1.0 <= fake_time.slept[0] <= 6.0


def test_retry_sleep_is_capped_and_gives_up(fake_time):
    def always():
        raise Exception("Error code: 429 - Limit resets at: 2999-01-01 00:00:00 UTC")
    with pytest.raises(Exception, match="429"):
        with_retry(always)
    assert len(fake_time.slept) == engine.RETRIES and max(fake_time.slept) <= engine.MAX_SLEEP_S


def test_other_errors_are_not_retried(fake_time):
    calls = []

    def bad():
        calls.append(1)
        raise ValueError("schema blew up")
    with pytest.raises(ValueError):
        with_retry(bad)
    assert len(calls) == 1 and not fake_time.slept


# ---- error isolation -------------------------------------------------------------------------------------------

def test_infrastructure_error_is_an_error_run_not_a_model_result(monkeypatch):
    monkeypatch.setattr(engine, "run_planner", lambda c: (_ for _ in ()).throw(ValueError("auth failed")))
    res = engine.run_planner_suite([_case()], runs=2)[0]
    assert all(r.is_error and not r.passed for r in res.runs) and res.status == "error"


def test_scorer_exception_is_isolated_and_other_cases_survive(monkeypatch):
    monkeypatch.setattr(engine, "run_planner", lambda c: None if c.id == "boom" else _plan())  # a None plan makes the scorer raise
    out = engine.run_planner_suite([_case("ok1"), _case("boom"), _case("ok2")])
    assert [r.status for r in out] == ["pass", "error", "pass"]


def test_runs_must_be_positive():
    with pytest.raises(ValueError):
        engine.run_planner_suite([_case()], runs=0)


# ---- summarize -------------------------------------------------------------------------------------------------

def _res(cid, *runs, tags=(), gap=None):
    return CaseResult(cid, "planner", list(tags), gap, list(runs))


def test_errored_runs_are_excluded_from_denominators_and_counted():
    ok, err = RunOutcome(True), RunOutcome(False, error="boom")
    s = summarize([_res("a", ok, ok), _res("b", err, err), _res("c", ok, err)])
    assert s["n_error_runs"] == 3 and s["n_error_cases"] == 1 and s["n_scored"] == 2
    assert s["pass_rate"] == 1.0                      # NOT 0.33: errors never drag the rate down


def test_all_errors_give_no_pass_rate_instead_of_zero():
    s = summarize([_res("a", RunOutcome(False, error="e"))])
    assert s["pass_rate"] is None and s["n_scored"] == 0


def test_known_gap_cases_are_excluded_from_headline_but_reported():
    s = summarize([_res("a", RunOutcome(True)), _res("g", RunOutcome(False), gap="known bug")])
    assert s["pass_rate"] == 1.0 and s["n_known_gap"] == 1 and s["known_gap_pass_rate"] == 0.0


def test_status_flaky_only_when_samples_disagree():
    assert _res("f", RunOutcome(True), RunOutcome(False)).status == "flaky"
    assert _res("p", RunOutcome(True), RunOutcome(True)).status == "pass"


def test_analyzer_headline_is_reported_with_and_without_the_category_check():
    only_category = RunOutcome(False, failed_checks=["failure_category"])
    real_failure = RunOutcome(False, failed_checks=["failure_category", "grounded"])
    s = summarize([_res("a", RunOutcome(True)), _res("b", only_category), _res("c", real_failure)])
    assert s["pass_rate"] == pytest.approx(1 / 3, abs=1e-3) and s["pass_rate_excl_category"] == pytest.approx(2 / 3, abs=1e-3)


def test_judge_errors_are_counted_not_averaged_away():
    faithful, broken = RunOutcome(True, judge={"faithful": True, "claims": []}), RunOutcome(True, judge={"error": "boom"})
    unfaithful = RunOutcome(True, judge={"faithful": False, "claims": [{"claim": "x", "quote": "y"}]})
    s = summarize([_res("a", faithful), _res("b", broken), _res("c", unfaithful)])
    assert s["judge_errors"] == 1 and s["judge_unfaithful_rate"] == 0.5
