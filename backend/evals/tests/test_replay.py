"""A replay starts a new run from a saved stage of an existing run and leaves the original untouched."""

import asyncio
from datetime import datetime
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient
from langgraph.checkpoint.memory import InMemorySaver

from app import main as main_module
from app import service
from app.graph import build_graph
from app.models.enums import ExecutionStatus
from app.models.schemas import (
    ExecutionEvidenceBundle, PlannedActionStep, TestExecutionPlan as Plan, TestValidationResult as ValidationResult,
    ValidationFailure,
)
from app.persistence.mappers import build_detail_payload, record_to_detail

NOW = datetime(2026, 1, 1)


def _plan(steps=1) -> Plan:
    planned = [PlannedActionStep(step_id=f"step_{i}", sequence_number=i, action_name="navigate_to_menu", action_description="x",
                                 parameters=[], expected_result="x") for i in range(1, steps + 1)]
    return Plan(plan_id="p", test_goal="g", planned_steps=planned, created_at=NOW)


def _validation(failed: bool) -> ValidationResult:
    failures = [ValidationFailure(assertion_id="a", failed_step_id="step_1", expected_value="x", actual_value="y", failure_reason="r")] if failed else []
    return ValidationResult(validation_status=ExecutionStatus.FAILED if failed else ExecutionStatus.PASSED,
                            passed_assertions=[], failed_assertions=failures, validation_summary="s", validated_at=NOW)


def _saved(failed: bool = True, steps: int = 1) -> dict:
    return {
        "run_id": "run_old", "user_instruction": "add a burger", "demo_scenario": "CHECKOUT_FAILURE",
        "active_execution_plan": _plan(steps), "executed_action_results": [], "step_verification_results": [],
        "execution_evidence_bundle": ExecutionEvidenceBundle(screenshots=[], console_logs=[], network_logs=[]),
        "validation_result": _validation(failed),
        # results of the first run that a replay must not carry over
        "failure_analysis_report": "old analysis", "structured_qa_report": "old report", "human_review_decision": "old decision",
        "jira_issue_key": "KAN-1", "rerun_attempt_count": 2,
    }


class _Graph:
    def __init__(self, saved=None, read_error=None, update_error=None):
        self.saved, self.read_error, self.update_error, self.updates = saved or {}, read_error, update_error, []

    async def aget_state(self, config):
        if self.read_error:
            raise self.read_error
        return SimpleNamespace(values=self.saved, next=())

    async def aupdate_state(self, config, values, as_node=None):
        if self.update_error:
            raise self.update_error
        self.updates.append((config["configurable"]["thread_id"], values, as_node))


def _record(status="COMPLETED", name="add a burger"):
    return SimpleNamespace(run_id="run_old", test_name=name, user_instruction="add a burger", execution_status=status)


def _wire(monkeypatch, graph, record):
    created, scheduled = [], []
    monkeypatch.setattr(service, "get_run", lambda run_id: record)
    monkeypatch.setattr(service, "get_graph", lambda: graph)
    monkeypatch.setattr(service, "create_run", lambda **kwargs: created.append(kwargs))
    monkeypatch.setattr(service, "create_channel", lambda run_id: None)
    monkeypatch.setattr(service, "_run_graph", lambda *args, **kwargs: (args, kwargs))
    monkeypatch.setattr(service, "_schedule", scheduled.append)
    return created, scheduled


def test_replaying_the_execution_reuses_the_plan_and_drops_every_old_result(monkeypatch):
    graph = _Graph(_saved())
    created, scheduled = _wire(monkeypatch, graph, _record())

    new_id = asyncio.run(service.replay_run("run_old", "execution"))

    thread, seed, as_node = graph.updates[0]
    assert thread == new_id and new_id != "run_old" and as_node == "test_planner"
    assert set(seed) == {"user_instruction", "demo_scenario", "active_execution_plan", "run_id", "replayed_from", "llm_fallbacks"}
    assert seed["run_id"] == new_id and seed["replayed_from"] == {"run_id": "run_old", "stage": "execution"}
    assert created == [{"run_id": new_id, "test_name": "add a burger (replay)", "user_instruction": "add a burger"}]
    assert scheduled == [((new_id, None), {"is_resume": True, "from_checkpoint": True, "trigger": "replay"})]


def test_replaying_the_analysis_keeps_the_saved_evidence_but_not_the_old_report(monkeypatch):
    graph = _Graph(_saved())
    _wire(monkeypatch, graph, _record())

    asyncio.run(service.replay_run("run_old", "analysis"))

    _, seed, as_node = graph.updates[0]
    assert as_node == "execution_validator"
    assert {"validation_result", "execution_evidence_bundle", "executed_action_results", "step_verification_results"} <= set(seed)
    assert not {"failure_analysis_report", "structured_qa_report", "human_review_decision", "jira_issue_key", "rerun_attempt_count"} & set(seed)


def test_a_replay_of_a_replay_keeps_a_single_suffix(monkeypatch):
    created, _ = _wire(monkeypatch, _Graph(_saved()), _record(name="add a burger (replay)"))
    asyncio.run(service.replay_run("run_old", "execution"))
    assert created[0]["test_name"] == "add a burger (replay)"


@pytest.mark.parametrize("stage, record, graph, reason", [
    ("nonsense", _record(), _Graph(_saved()), "Unknown replay stage"),
    ("execution", _record(status="RUNNING"), _Graph(_saved()), "still running"),
    ("execution", None, _Graph(_saved()), "still running"),
    ("execution", _record(), _Graph({}), "no saved plan"),
    ("execution", _record(), _Graph(_saved(steps=0)), "no saved plan"),
    ("analysis", _record(), _Graph(_saved(failed=False)), "nothing to analyze"),
    ("execution", _record(), _Graph(read_error=OSError("locked")), "could not be read"),
    ("execution", _record(), _Graph(_saved(), update_error=RuntimeError("write failed")), "could not be prepared"),
])
def test_runs_that_cannot_be_replayed_are_refused_and_nothing_is_created(monkeypatch, stage, record, graph, reason):
    created, scheduled = _wire(monkeypatch, graph, record)

    with pytest.raises(service.ReplayNotPossible, match=reason):
        asyncio.run(service.replay_run("run_old", stage))

    assert created == [] and scheduled == []


@pytest.mark.parametrize("stage, expected_next", [("execution", ("test_executor",)), ("analysis", ("failure_analysis",))])
def test_the_new_run_really_starts_at_the_chosen_node(monkeypatch, stage, expected_next):
    """Uses the real graph: the stored state decides which node runs next, and old results are gone."""
    async def scenario():
        graph = build_graph(checkpointer=InMemorySaver())
        await graph.aupdate_state({"configurable": {"thread_id": "run_old"}}, _saved(), as_node="execution_validator")
        _wire(monkeypatch, graph, _record())
        new_id = await service.replay_run("run_old", stage)
        return new_id, await graph.aget_state({"configurable": {"thread_id": new_id}})

    new_id, snapshot = asyncio.run(scenario())

    assert snapshot.next == expected_next
    assert snapshot.values["run_id"] == new_id
    assert snapshot.values["replayed_from"] == {"run_id": "run_old", "stage": stage}
    assert "failure_analysis_report" not in snapshot.values and "jira_issue_key" not in snapshot.values


def test_replay_endpoint_maps_outcomes_to_http_codes(monkeypatch):
    client = TestClient(main_module.app)  # no `with`: skips the real startup
    calls = []

    async def fake_replay(run_id, stage):
        calls.append((run_id, stage))
        if run_id == "refused":
            raise service.ReplayNotPossible("This run has no saved plan to replay.")
        return "run_new"

    monkeypatch.setattr(main_module, "get_run", lambda run_id: None if run_id == "missing" else object())
    monkeypatch.setattr(main_module, "replay_run", fake_replay)

    assert client.post("/runs/missing/replay", json={"from_stage": "execution"}).status_code == 404
    refused = client.post("/runs/refused/replay", json={"from_stage": "analysis"})
    assert refused.status_code == 409 and refused.json()["detail"] == "This run has no saved plan to replay."
    assert client.post("/runs/ok/replay", json={"from_stage": "execution"}).json() == {"run_id": "run_new"}
    assert client.post("/runs/ok/replay", json={"from_stage": "nonsense"}).status_code == 422
    assert calls == [("refused", "analysis"), ("ok", "execution")]


def test_the_replay_link_is_saved_and_shown_in_the_run_detail():
    payload = build_detail_payload({"replayed_from": {"run_id": "run_old", "stage": "analysis"}})
    assert payload["replay"] == {"run_id": "run_old", "stage": "analysis"}
    assert build_detail_payload({})["replay"] is None

    def detail(detail_json):
        return record_to_detail(SimpleNamespace(
            run_id="r", test_name="t", user_instruction="i", execution_status="PAUSED", review_status="PENDING", recovered=False,
            recovery_count=0, severity=None, jira_issue_key=None, started_at=NOW, completed_at=None, duration_ms=None, detail_json=detail_json))

    assert detail(payload).replay.run_id == "run_old" and detail(payload).replay.stage == "analysis"
    assert detail({"execution_plan": None}).replay is None
