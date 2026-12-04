"""Agent crashes (LLM/provider/infra) must surface as ERROR, never as a FAILED test verdict on the app."""

import asyncio
from datetime import datetime
from types import SimpleNamespace

from app import service
from app.models.api_schemas import RunExecutionStatus
from app.models.enums import ExecutionStatus
from app.models.schemas import StepVerificationResult
from app.persistence.mappers import MAX_ERROR_MESSAGE_CHARS, error_to_finalize, record_to_detail


def _step_result() -> StepVerificationResult:
    t = datetime(2026, 1, 1)
    return StepVerificationResult(step_id="step_001", action_name="login", execution_status=ExecutionStatus.COMPLETED,
                                  started_at=t, completed_at=t)


def test_error_is_not_a_failed_verdict_and_keeps_the_partial_result():
    state = {"step_verification_results": [_step_result()], "jira_issue_key": "KAN-1"}
    out = error_to_finalize(state, "failure_analysis", RuntimeError("provider down"))

    assert out["execution_status"] == RunExecutionStatus.ERROR
    assert out["severity"] is None
    assert out["jira_issue_key"] == "KAN-1"
    assert out["detail_json"]["agent_error"] == {"node": "failure_analysis", "message": "RuntimeError: provider down", "resumable": True}
    assert [s["step_id"] for s in out["detail_json"]["step_results"]] == ["step_001"]


def test_error_message_is_redacted_and_capped():
    secret = "https://x.test/cb?token=abc123 " + "z" * 2000
    out = error_to_finalize(None, None, ValueError(secret))
    message = out["detail_json"]["agent_error"]["message"]

    assert "abc123" not in message
    assert len(message) <= MAX_ERROR_MESSAGE_CHARS
    assert out["detail_json"]["agent_error"]["node"] is None


def _record(detail_json):
    return SimpleNamespace(
        run_id="run_x", test_name="t", user_instruction="i", execution_status="ERROR", review_status="NOT_REQUIRED",
        recovered=False, recovery_count=0, severity=None, jira_issue_key=None, started_at=datetime(2026, 1, 1),
        completed_at=None, duration_ms=None, detail_json=detail_json,
    )


def test_detail_exposes_agent_error_and_tolerates_legacy_error_rows():
    new_row = record_to_detail(_record({"agent_error": {"node": "test_planner", "message": "boom"}}))
    assert new_row.summary.execution_status == RunExecutionStatus.ERROR
    assert new_row.error.node == "test_planner" and new_row.error.message == "boom"

    legacy_row = record_to_detail(_record({"error": "old string error", "traceback": "..."}))
    assert legacy_row.error is None


def test_crash_in_a_node_is_finalized_as_error_with_the_failing_node(monkeypatch):
    class CrashingGraph:
        async def ainvoke(self, *args, **kwargs):
            raise RuntimeError("Error code: 400")

        async def aget_state(self, config):
            return SimpleNamespace(values={"step_verification_results": [_step_result()]}, next=("qa_report_generator",))

    finalized = {}
    monkeypatch.setattr(service, "get_graph", lambda: CrashingGraph())
    monkeypatch.setattr(service, "finalize_run", lambda **kwargs: finalized.update(kwargs))
    monkeypatch.setattr(service, "close_channel", lambda run_id: None)

    asyncio.run(service._run_graph("run_x", {"user_instruction": "x"}, is_resume=False))

    assert finalized["execution_status"] == RunExecutionStatus.ERROR
    assert finalized["detail_json"]["agent_error"]["node"] == "qa_report_generator"
    assert finalized["detail_json"]["step_results"][0]["step_id"] == "step_001"


def test_crash_is_still_recorded_when_the_checkpoint_cannot_be_read(monkeypatch):
    class BrokenGraph:
        async def ainvoke(self, *args, **kwargs):
            raise RuntimeError("boom")

        async def aget_state(self, config):
            raise OSError("checkpoint db locked")

    finalized = {}
    monkeypatch.setattr(service, "get_graph", lambda: BrokenGraph())
    monkeypatch.setattr(service, "finalize_run", lambda **kwargs: finalized.update(kwargs))
    monkeypatch.setattr(service, "close_channel", lambda run_id: None)

    asyncio.run(service._run_graph("run_x", {"user_instruction": "x"}, is_resume=False))

    assert finalized["execution_status"] == RunExecutionStatus.ERROR
    assert finalized["detail_json"]["agent_error"] == {"node": None, "message": "RuntimeError: boom", "resumable": False}


class _SlowGraph:
    """A graph whose run takes `seconds`. Until it finishes, next=("test_executor",) is the node that was running."""

    def __init__(self, seconds: float, error: Exception | None = None):
        self.seconds, self.error, self.done = seconds, error, False

    async def ainvoke(self, *args, **kwargs):
        await asyncio.sleep(self.seconds)
        if self.error:
            raise self.error
        self.done = True

    async def aget_state(self, config):
        return SimpleNamespace(values={"step_verification_results": [_step_result()]}, next=() if self.done else ("test_executor",))


def _run_with_limit(monkeypatch, graph, limit: float) -> dict:
    finalized = {}
    monkeypatch.setattr(service, "RUN_TIMEOUT_SECONDS", limit)
    monkeypatch.setattr(service, "get_graph", lambda: graph)
    monkeypatch.setattr(service, "finalize_run", lambda **kwargs: finalized.update(kwargs))
    monkeypatch.setattr(service, "close_channel", lambda run_id: None)
    asyncio.run(service._run_graph("run_x", {"user_instruction": "x"}, is_resume=False))
    return finalized


def test_a_run_over_the_time_limit_stops_as_a_retryable_error_at_the_node_that_was_running(monkeypatch):
    finalized = _run_with_limit(monkeypatch, _SlowGraph(5), limit=0.05)

    assert finalized["execution_status"] == RunExecutionStatus.ERROR
    assert finalized["detail_json"]["agent_error"] == {
        "node": "test_executor", "resumable": True,
        "message": "RunTimeoutError: The run took longer than 0.05s and was stopped (RUN_TIMEOUT_SECONDS)",
    }
    assert finalized["detail_json"]["step_results"][0]["step_id"] == "step_001"  # what it had produced is kept


def test_a_run_inside_the_limit_is_not_touched(monkeypatch):
    finalized = _run_with_limit(monkeypatch, _SlowGraph(0.01), limit=5)
    assert finalized["execution_status"] == RunExecutionStatus.COMPLETED


def test_a_limit_of_zero_means_no_limit(monkeypatch):
    finalized = _run_with_limit(monkeypatch, _SlowGraph(0.1), limit=0)
    assert finalized["execution_status"] == RunExecutionStatus.COMPLETED


def test_a_timeout_raised_inside_a_node_is_not_reported_as_the_run_limit(monkeypatch):
    finalized = _run_with_limit(monkeypatch, _SlowGraph(0, error=TimeoutError("a node's own wait ran out")), limit=5)

    message = finalized["detail_json"]["agent_error"]["message"]
    assert message == "TimeoutError: a node's own wait ran out"
