"""A server stop must not leave runs spinning forever, and a stopped run can continue from its last checkpoint."""

import asyncio
from datetime import datetime
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app import main as main_module
from app import service
from app.models.api_schemas import RunExecutionStatus, RunReviewStatus
from app.persistence import run_repository
from app.persistence.database import Base
from app.persistence.mappers import error_to_finalize, record_to_detail


# ---------------------------------------------------------------- repository (real SQLite, temp file)
@pytest.fixture
def repo(monkeypatch, tmp_path):
    engine = create_engine(f"sqlite:///{tmp_path}/runs.db")
    Base.metadata.create_all(engine)
    monkeypatch.setattr(run_repository, "SessionLocal", sessionmaker(bind=engine))
    return run_repository


def _finish(repo, run_id: str, status: RunExecutionStatus) -> None:
    repo.finalize_run(run_id=run_id, execution_status=status, review_status=RunReviewStatus.NOT_REQUIRED, recovered=False,
                      recovery_count=0, severity=None, jira_issue_key=None, detail_json={})


def test_only_unfinished_runs_are_listed_as_active(repo):
    for run_id in ("running", "paused", "done", "failed", "errored"):
        repo.create_run(run_id, run_id, "x")
    repo.mark_pending("paused", {})
    _finish(repo, "done", RunExecutionStatus.COMPLETED)
    _finish(repo, "failed", RunExecutionStatus.FAILED)
    _finish(repo, "errored", RunExecutionStatus.ERROR)

    assert {r.run_id for r in repo.list_active_runs()} == {"running", "paused"}


def test_a_run_can_be_claimed_for_resume_only_once(repo):
    repo.create_run("r1", "r1", "x")
    _finish(repo, "r1", RunExecutionStatus.ERROR)

    assert repo.claim_for_resume("r1") is True
    record = repo.get_run("r1")
    assert record.execution_status == "RUNNING" and record.completed_at is None and record.duration_ms is None
    assert repo.claim_for_resume("r1") is False  # a second click must not start a duplicate


@pytest.mark.parametrize("status", [RunExecutionStatus.COMPLETED, RunExecutionStatus.FAILED])
def test_only_error_runs_can_be_claimed(repo, status):
    repo.create_run("r1", "r1", "x")
    _finish(repo, "r1", status)
    assert repo.claim_for_resume("r1") is False


# ---------------------------------------------------------------- the startup sweep
class _Graph:
    def __init__(self, snapshots: dict):
        self.snapshots, self.invoked = snapshots, []

    async def aget_state(self, config):
        snapshot = self.snapshots[config["configurable"]["thread_id"]]
        if isinstance(snapshot, Exception):
            raise snapshot
        return snapshot

    async def ainvoke(self, payload, config=None):
        self.invoked.append(payload)


def _snapshot(next_nodes, values=None):
    return SimpleNamespace(next=tuple(next_nodes), values=values or {})


def _sweep(monkeypatch, rows: dict, snapshots: dict):
    """rows: {run_id: status}. Returns (recovered_count, {run_id: finalize kwargs})."""
    finalized = {}
    monkeypatch.setattr(service, "get_graph", lambda: _Graph(snapshots))
    monkeypatch.setattr(service, "list_active_runs", lambda: [SimpleNamespace(run_id=r, execution_status=s) for r, s in rows.items()])
    monkeypatch.setattr(service, "finalize_run", lambda run_id, **kwargs: finalized.update({run_id: kwargs}))
    return asyncio.run(service.recover_orphaned_runs()), finalized


def test_a_run_left_running_by_a_restart_becomes_a_resumable_error(monkeypatch):
    count, finalized = _sweep(monkeypatch, {"r1": "RUNNING"}, {"r1": _snapshot(["test_executor"])})

    error = finalized["r1"]["detail_json"]["agent_error"]
    assert count == 1 and finalized["r1"]["execution_status"] == RunExecutionStatus.ERROR
    assert error["node"] == "test_executor" and error["resumable"] is True
    assert "The server stopped while this run was in progress" in error["message"]


def test_a_run_waiting_for_a_human_survives_the_restart(monkeypatch):
    count, finalized = _sweep(monkeypatch, {"r1": "PAUSED"}, {"r1": _snapshot(["human_review"])})
    assert count == 0 and finalized == {}


def test_a_paused_run_that_was_being_resumed_is_an_orphan_too(monkeypatch):
    count, finalized = _sweep(monkeypatch, {"r1": "PAUSED"}, {"r1": _snapshot(["test_executor"])})
    assert count == 1 and finalized["r1"]["detail_json"]["agent_error"]["node"] == "test_executor"


def test_a_run_that_stopped_while_filing_jira_is_not_resumable(monkeypatch):
    _, finalized = _sweep(monkeypatch, {"r1": "RUNNING"}, {"r1": _snapshot(["jira_ticket_creator"])})
    assert finalized["r1"]["detail_json"]["agent_error"]["resumable"] is False  # re-running it could file a second ticket


def test_a_run_that_never_got_a_checkpoint_is_marked_but_cannot_resume(monkeypatch):
    _, finalized = _sweep(monkeypatch, {"r1": "RUNNING"}, {"r1": _snapshot([])})
    assert finalized["r1"]["detail_json"]["agent_error"] == {
        "node": None, "message": "InterruptedError: The server stopped while this run was in progress", "resumable": False}


def test_an_unreadable_checkpoint_never_hides_a_running_run_but_never_touches_a_paused_one(monkeypatch):
    broken = OSError("checkpoint db locked")
    count, finalized = _sweep(monkeypatch, {"running": "RUNNING", "paused": "PAUSED"}, {"running": broken, "paused": broken})

    assert count == 1 and list(finalized) == ["running"]
    assert finalized["running"]["detail_json"]["agent_error"]["resumable"] is False


def test_one_bad_run_does_not_stop_the_sweep(monkeypatch):
    finalized = {}

    def flaky_finalize(run_id, **kwargs):
        if run_id == "bad":
            raise RuntimeError("db write failed")
        finalized[run_id] = kwargs

    snapshots = {"bad": _snapshot(["test_executor"]), "good": _snapshot(["test_planner"])}
    monkeypatch.setattr(service, "get_graph", lambda: _Graph(snapshots))
    monkeypatch.setattr(service, "list_active_runs", lambda: [SimpleNamespace(run_id=r, execution_status="RUNNING") for r in snapshots])
    monkeypatch.setattr(service, "finalize_run", flaky_finalize)

    assert asyncio.run(service.recover_orphaned_runs()) == 1 and list(finalized) == ["good"]


# ---------------------------------------------------------------- resuming from the last checkpoint
def _errored_record(resumable=True, status="ERROR"):
    return SimpleNamespace(run_id="r1", execution_status=status,
                           detail_json={"agent_error": {"node": "test_planner", "message": "m", "resumable": resumable}})


def _wire_resume(monkeypatch, record, snapshot, claim=True):
    scheduled, claims = [], []
    monkeypatch.setattr(service, "get_run", lambda run_id: record)
    monkeypatch.setattr(service, "get_graph", lambda: _Graph({"r1": snapshot}))
    monkeypatch.setattr(service, "claim_for_resume", lambda run_id: claims.append(run_id) or claim)
    monkeypatch.setattr(service, "create_channel", lambda run_id: None)
    monkeypatch.setattr(service, "_run_graph", lambda *args, **kwargs: (args, kwargs))
    monkeypatch.setattr(service, "_schedule", scheduled.append)
    return scheduled, claims


def test_an_errored_run_continues_from_its_checkpoint(monkeypatch):
    scheduled, claims = _wire_resume(monkeypatch, _errored_record(), _snapshot(["test_planner"]))

    asyncio.run(service.resume_failed_run("r1"))

    assert claims == ["r1"]
    assert scheduled == [(("r1", None), {"is_resume": True, "from_checkpoint": True, "trigger": "retry"})]


@pytest.mark.parametrize("record, snapshot, reason", [
    (None, _snapshot(["test_planner"]), "resumable Agent error"),
    (_errored_record(status="COMPLETED"), _snapshot(["test_planner"]), "resumable Agent error"),
    (_errored_record(resumable=False), _snapshot(["test_planner"]), "resumable Agent error"),
    (_errored_record(), _snapshot([]), "no saved checkpoint"),
    (_errored_record(), _snapshot(["jira_ticket_creator"]), "no saved checkpoint"),
    (_errored_record(), OSError("locked"), "could not be read"),
])
def test_runs_that_cannot_continue_are_refused_and_nothing_starts(monkeypatch, record, snapshot, reason):
    scheduled, claims = _wire_resume(monkeypatch, record, snapshot)

    with pytest.raises(service.ResumeNotPossible, match=reason):
        asyncio.run(service.resume_failed_run("r1"))

    assert scheduled == [] and claims == []


def test_a_second_click_is_refused_so_the_run_never_executes_twice(monkeypatch):
    scheduled, _ = _wire_resume(monkeypatch, _errored_record(), _snapshot(["test_planner"]), claim=False)

    with pytest.raises(service.ResumeNotPossible, match="already being resumed"):
        asyncio.run(service.resume_failed_run("r1"))

    assert scheduled == []


def test_continuing_from_a_checkpoint_runs_the_graph_with_no_new_input(monkeypatch):
    graph = _Graph({"r1": _snapshot([], {})})
    finalized = {}
    monkeypatch.setattr(service, "get_graph", lambda: graph)
    monkeypatch.setattr(service, "finalize_run", lambda run_id, **kwargs: finalized.update({run_id: kwargs}))
    monkeypatch.setattr(service, "close_channel", lambda run_id: None)

    asyncio.run(service._run_graph("r1", None, is_resume=True, from_checkpoint=True))

    assert graph.invoked == [None]  # continue where it stopped; do not restart or feed a decision
    assert finalized["r1"]["execution_status"] == RunExecutionStatus.COMPLETED


# ---------------------------------------------------------------- what the API exposes
def test_resumable_flag_is_saved_per_node_and_shown_in_the_detail():
    assert error_to_finalize({}, "test_planner", RuntimeError("x"))["detail_json"]["agent_error"]["resumable"] is True
    assert error_to_finalize({}, "jira_ticket_creator", RuntimeError("x"))["detail_json"]["agent_error"]["resumable"] is False
    assert error_to_finalize({}, None, RuntimeError("x"))["detail_json"]["agent_error"]["resumable"] is False

    def detail(agent_error):
        record = SimpleNamespace(run_id="r1", test_name="t", user_instruction="i", execution_status="ERROR", review_status="NOT_REQUIRED",
                                 recovered=False, recovery_count=0, severity=None, jira_issue_key=None, started_at=datetime(2026, 1, 1),
                                 completed_at=None, duration_ms=None, detail_json={"agent_error": agent_error})
        return record_to_detail(record)

    assert detail({"node": "test_planner", "message": "m", "resumable": True}).error.resumable is True
    assert detail({"node": "test_planner", "message": "m"}).error.resumable is False  # older rows do not have the field


def test_resume_endpoint_maps_outcomes_to_http_codes(monkeypatch):
    client = TestClient(main_module.app)  # no `with`: skips the real startup (databases, sweep)
    attempts = []

    async def fake_resume(run_id):
        attempts.append(run_id)
        if run_id == "refused":
            raise service.ResumeNotPossible("This run is already being resumed.")

    monkeypatch.setattr(main_module, "get_run", lambda run_id: None if run_id == "missing" else object())
    monkeypatch.setattr(main_module, "resume_failed_run", fake_resume)

    assert client.post("/runs/missing/resume").status_code == 404
    refused = client.post("/runs/refused/resume")
    assert refused.status_code == 409 and refused.json()["detail"] == "This run is already being resumed."
    assert client.post("/runs/ok/resume").json() == {"ok": True}
    assert attempts == ["refused", "ok"]
