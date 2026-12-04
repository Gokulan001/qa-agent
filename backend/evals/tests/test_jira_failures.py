"""A Jira problem must be shown to the user, never silent, and trying again must not file a second ticket."""

import asyncio
from datetime import datetime
from types import SimpleNamespace

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app import main as main_module
from app import service
from app.models.api_schemas import RunExecutionStatus, RunReviewStatus
from app.models.enums import SeverityLevel
from app.models.schemas import StructuredQAReport
from app.nodes import jira as jira_module
from app.persistence import run_repository
from app.persistence.database import Base
from app.persistence.mappers import build_detail_payload, record_to_detail

NOW = datetime(2026, 1, 1)
JIRA_ENV = {"JIRA_BASE_URL": "https://example.atlassian.net/", "JIRA_EMAIL": "qa@example.com",
            "JIRA_API_TOKEN": "token", "JIRA_PROJECT_KEY": "KAN"}


@pytest.fixture
def jira_env(monkeypatch):
    for name, value in JIRA_ENV.items():
        monkeypatch.setenv(name, value)


def _report() -> StructuredQAReport:
    return StructuredQAReport(report_id="r1", issue_summary="Checkout fails", reproduction_steps=["a"], expected_behavior="e",
                              actual_behavior="a", severity_level=SeverityLevel.MEDIUM, evidence_summary="ev", recommended_fix="f",
                              generated_at=NOW)


def _response(status: int, body: dict | None = None, text: str = "") -> httpx.Response:
    request = httpx.Request("POST", "https://example.atlassian.net/rest/api/3/issue")
    return httpx.Response(status, json=body, request=request) if body is not None else httpx.Response(status, text=text, request=request)


class _Http:
    """Stands in for httpx.get / httpx.post and records what was sent."""

    def __init__(self, monkeypatch, get=None, post=None):
        self.gets, self.posts = [], []
        self._get, self._post = get, post
        monkeypatch.setattr(jira_module.httpx, "get", self.get)
        monkeypatch.setattr(jira_module.httpx, "post", self.post)

    def get(self, url, **kwargs):
        self.gets.append((url, kwargs))
        return self._call(self._get)

    def post(self, url, **kwargs):
        self.posts.append((url, kwargs))
        return self._call(self._post)

    @staticmethod
    def _call(result):
        if isinstance(result, Exception):
            raise result
        return result


FOUND = _response(200, {"issues": [{"key": "KAN-9"}]})
NOT_FOUND = _response(200, {"issues": []})
CREATED = _response(201, {"key": "KAN-10"})


# ---------------------------------------------------------------- readable reasons
@pytest.mark.parametrize("error, expected", [
    (httpx.ReadTimeout("slow"), "Jira did not answer in time (10s limit)"),
    (httpx.ConnectError("refused"), "Jira could not be reached"),
    (httpx.HTTPStatusError("x", request=None, response=_response(401, text="no")), "Jira rejected the credentials (HTTP 401), check JIRA_EMAIL and JIRA_API_TOKEN"),
    (httpx.HTTPStatusError("x", request=None, response=_response(403, text="no")), "Jira rejected the credentials (HTTP 403)"),
    (httpx.HTTPStatusError("x", request=None, response=_response(503, text="down")), "Jira reported a server error (HTTP 503)"),
    (httpx.HTTPStatusError("x", request=None, response=_response(400, text='{"errors":{"issuetype":"bad type"}}')), 'Jira rejected the ticket (HTTP 400): {"errors":{"issuetype":"bad type"}}'),
])
def test_jira_problems_are_described_in_plain_words(error, expected):
    assert expected in jira_module._describe_jira_error(error)


def test_a_long_jira_rejection_is_cut_short():
    error = httpx.HTTPStatusError("x", request=None, response=_response(400, text="x" * 5000))
    assert len(jira_module._describe_jira_error(error)) < jira_module.MAX_ERROR_CHARS + 60


# ---------------------------------------------------------------- creating the ticket
def test_creating_a_ticket_returns_its_key_and_link(monkeypatch, jira_env):
    http = _Http(monkeypatch, post=CREATED)
    payload = jira_module.build_jira_issue_payload(_report(), run_id="run_abc")

    key, url = jira_module.create_jira_issue(payload, {"type": "doc"})

    assert (key, url) == ("KAN-10", "https://example.atlassian.net/browse/KAN-10")
    assert http.posts[0][1]["json"]["fields"]["labels"] == ["qa-agent", "ai-generated", "qa-run_abc"]


@pytest.mark.parametrize("failure, reason", [
    (httpx.ReadTimeout("slow"), "did not answer in time"),
    (httpx.ConnectError("refused"), "could not be reached"),
    (httpx.HTTPStatusError("x", request=None, response=_response(401, text="no")), "rejected the credentials"),
])
def test_a_jira_failure_raises_a_readable_error_instead_of_returning_nothing(monkeypatch, jira_env, failure, reason):
    class Failing(_Http):
        def post(self, url, **kwargs):
            raise failure

    Failing(monkeypatch)
    with pytest.raises(jira_module.JiraTicketError, match=reason):
        jira_module.create_jira_issue(jira_module.build_jira_issue_payload(_report()), {})


def test_an_error_status_from_jira_is_reported(monkeypatch, jira_env):
    _Http(monkeypatch, post=_response(401, text="Unauthorized"))
    with pytest.raises(jira_module.JiraTicketError, match="HTTP 401"):
        jira_module.create_jira_issue(jira_module.build_jira_issue_payload(_report()), {})


def test_missing_settings_name_the_variables_to_set(monkeypatch):
    for name in JIRA_ENV:
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setattr(jira_module, "load_dotenv", lambda: None)

    with pytest.raises(jira_module.JiraTicketError, match="JIRA_BASE_URL.*JIRA_PROJECT_KEY"):
        jira_module.create_jira_issue(jira_module.build_jira_issue_payload(_report()), {})


# ---------------------------------------------------------------- not filing a second ticket
def test_an_existing_ticket_for_the_run_is_found_by_its_label(monkeypatch, jira_env):
    http = _Http(monkeypatch, get=FOUND)

    assert jira_module.find_ticket_for_run("run_abc") == ("KAN-9", "https://example.atlassian.net/browse/KAN-9")
    assert 'labels = "qa-run_abc"' in http.gets[0][1]["params"]["jql"]


def test_no_ticket_means_none(monkeypatch, jira_env):
    _Http(monkeypatch, get=NOT_FOUND)
    assert jira_module.find_ticket_for_run("run_abc") is None


@pytest.mark.parametrize("failure", [httpx.ReadTimeout("slow"), _response(410, text="gone"), _response(200, text="not json")])
def test_a_failed_search_counts_as_not_found_so_the_ticket_can_still_be_created(monkeypatch, jira_env, failure):
    _Http(monkeypatch, get=failure)
    assert jira_module.find_ticket_for_run("run_abc") is None


def test_an_existing_ticket_is_reused_and_nothing_new_is_created(monkeypatch, jira_env):
    http = _Http(monkeypatch, get=FOUND, post=CREATED)

    result = jira_module.file_jira_ticket({"structured_qa_report": _report()}, "run_abc")

    assert result["jira_issue_key"] == "KAN-9" and result["jira_error"] is None
    assert http.posts == []


def test_a_new_ticket_gets_its_screenshots(monkeypatch, jira_env):
    _Http(monkeypatch, get=NOT_FOUND, post=CREATED)
    attached = []
    monkeypatch.setattr(jira_module, "attach_screenshots_to_jira", lambda issue_key, screenshot_paths: attached.append((issue_key, screenshot_paths)))
    evidence = SimpleNamespace(screenshots=[SimpleNamespace(file_path="a.png"), SimpleNamespace(file_path=None)], console_logs=[], network_logs=[])

    result = jira_module.file_jira_ticket({"structured_qa_report": _report(), "execution_evidence_bundle": evidence}, "run_abc")

    assert result["jira_issue_key"] == "KAN-10" and result["jira_error"] is None
    assert attached == [("KAN-10", ["a.png"])]


# ---------------------------------------------------------------- a failure is returned, not raised or hidden
def test_a_jira_failure_comes_back_as_a_reason_and_the_report_is_kept(monkeypatch, jira_env):
    _Http(monkeypatch, get=NOT_FOUND, post=_response(503, text="down"))
    attached = []
    monkeypatch.setattr(jira_module, "attach_screenshots_to_jira", lambda **kwargs: attached.append(kwargs))

    result = jira_module.file_jira_ticket({"structured_qa_report": _report()}, "run_abc")

    assert result["jira_issue_key"] is None and result["jira_issue_url"] is None
    assert result["jira_error"] == "Jira reported a server error (HTTP 503)"
    assert result["jira_issue_payload"].issue_summary == "Checkout fails"
    assert attached == []


def test_the_graph_node_reports_the_failure_in_state(monkeypatch, jira_env):
    _Http(monkeypatch, get=NOT_FOUND, post=httpx.ConnectError("refused"))

    update = jira_module.jira_ticket_creation_node({"structured_qa_report": _report()}, {"configurable": {"thread_id": "run_abc"}})

    assert update["jira_error"] == "Jira could not be reached" and update["jira_issue_key"] is None
    assert "completed_at" in update


def test_the_jira_outage_demo_fails_like_a_real_timeout_without_calling_jira(monkeypatch, jira_env):
    http = _Http(monkeypatch, get=NOT_FOUND, post=CREATED)

    update = jira_module.jira_ticket_creation_node(
        {"structured_qa_report": _report(), "demo_scenario": "JIRA_OUTAGE"}, {"configurable": {"thread_id": "run_abc"}})

    assert update["jira_error"] == "Jira did not answer in time (10s limit)"
    assert http.posts == []


def test_the_reason_is_saved_with_the_run_and_shown_in_the_detail():
    payload = build_detail_payload({"jira_error": "Jira could not be reached"})
    assert payload["jira_error"] == "Jira could not be reached"

    record = SimpleNamespace(run_id="r1", test_name="t", user_instruction="i", execution_status="FAILED", review_status="APPROVED",
                             recovered=False, recovery_count=0, severity=None, jira_issue_key=None, started_at=NOW,
                             completed_at=None, duration_ms=None, detail_json=payload)
    assert record_to_detail(record).jira_error == "Jira could not be reached"
    assert record_to_detail(SimpleNamespace(**{**record.__dict__, "detail_json": {}})).jira_error is None  # older rows


# ---------------------------------------------------------------- trying again later
@pytest.fixture
def repo(monkeypatch, tmp_path):
    engine = create_engine(f"sqlite:///{tmp_path}/runs.db")
    Base.metadata.create_all(engine)
    monkeypatch.setattr(run_repository, "SessionLocal", sessionmaker(bind=engine))
    return run_repository


def test_a_later_attempt_updates_the_ticket_and_clears_the_reason(repo):
    repo.create_run("r1", "r1", "x")
    repo.finalize_run(run_id="r1", execution_status=RunExecutionStatus.FAILED, review_status=RunReviewStatus.APPROVED, recovered=False,
                      recovery_count=0, severity="MEDIUM", jira_issue_key=None,
                      detail_json={"qa_report": {"k": 1}, "jira_error": "Jira could not be reached"})

    repo.update_jira_result("r1", "KAN-10", "https://example.atlassian.net/browse/KAN-10", None)

    record = repo.get_run("r1")
    assert record.jira_issue_key == "KAN-10"
    assert record.detail_json["jira_error"] is None and record.detail_json["jira_issue_url"].endswith("KAN-10")
    assert record.detail_json["qa_report"] == {"k": 1}  # the rest of the record is untouched


class _Graph:
    def __init__(self, values):
        self.values = values

    async def aget_state(self, config):
        if isinstance(self.values, Exception):
            raise self.values
        return SimpleNamespace(values=self.values, next=())


def _failed_record(key=None, error="Jira could not be reached"):
    return SimpleNamespace(run_id="r1", jira_issue_key=key, detail_json={"jira_error": error} if error else {})


def _wire_retry(monkeypatch, record, values=None, result=None):
    saved = []
    monkeypatch.setattr(service, "get_run", lambda run_id: record)
    monkeypatch.setattr(service, "get_graph", lambda: _Graph({"structured_qa_report": _report()} if values is None else values))
    monkeypatch.setattr(service, "file_jira_ticket", lambda state, run_id: result or {"jira_issue_key": "KAN-10", "jira_issue_url": "u", "jira_error": None})
    monkeypatch.setattr(service, "update_jira_result", lambda *args: saved.append(args))
    return saved


def test_retrying_files_the_ticket_and_saves_it(monkeypatch):
    saved = _wire_retry(monkeypatch, _failed_record())

    assert asyncio.run(service.retry_jira_ticket("r1")) == {"jira_issue_key": "KAN-10", "jira_error": None}
    assert saved == [("r1", "KAN-10", "u", None)]


def test_a_second_failure_keeps_the_new_reason(monkeypatch):
    saved = _wire_retry(monkeypatch, _failed_record(), result={"jira_issue_key": None, "jira_issue_url": None, "jira_error": "Jira reported a server error (HTTP 503)"})

    assert asyncio.run(service.retry_jira_ticket("r1"))["jira_error"] == "Jira reported a server error (HTTP 503)"
    assert saved == [("r1", None, None, "Jira reported a server error (HTTP 503)")]


@pytest.mark.parametrize("record, values, reason", [
    (None, None, "could not be created"),
    (_failed_record(key="KAN-1"), None, "could not be created"),  # already has a ticket
    (_failed_record(error=None), None, "could not be created"),  # never failed to file one
    (_failed_record(), OSError("locked"), "could not be read"),
    (_failed_record(), {}, "no saved report"),
])
def test_a_run_that_cannot_file_a_ticket_is_refused_and_nothing_is_saved(monkeypatch, record, values, reason):
    saved = _wire_retry(monkeypatch, record, values=values)

    with pytest.raises(service.JiraNotPossible, match=reason):
        asyncio.run(service.retry_jira_ticket("r1"))

    assert saved == [] and "r1" not in service._jira_in_flight


def test_a_second_click_while_the_first_is_running_is_refused(monkeypatch):
    _wire_retry(monkeypatch, _failed_record())
    service._jira_in_flight.add("r1")
    try:
        with pytest.raises(service.JiraNotPossible, match="already being created"):
            asyncio.run(service.retry_jira_ticket("r1"))
    finally:
        service._jira_in_flight.discard("r1")


def test_the_run_can_be_retried_again_after_an_unexpected_error(monkeypatch):
    _wire_retry(monkeypatch, _failed_record())

    def broken(state, run_id):
        raise RuntimeError("bug")

    monkeypatch.setattr(service, "file_jira_ticket", broken)
    with pytest.raises(RuntimeError):
        asyncio.run(service.retry_jira_ticket("r1"))

    assert "r1" not in service._jira_in_flight


def test_jira_endpoint_maps_outcomes_to_http_codes(monkeypatch):
    client = TestClient(main_module.app)  # no `with`: skips the real startup (databases, sweep)

    async def fake_retry(run_id):
        if run_id == "refused":
            raise service.JiraNotPossible("A ticket is already being created for this run.")
        return {"jira_issue_key": "KAN-10", "jira_error": None}

    monkeypatch.setattr(main_module, "get_run", lambda run_id: None if run_id == "missing" else object())
    monkeypatch.setattr(main_module, "retry_jira_ticket", fake_retry)

    assert client.post("/runs/missing/jira").status_code == 404
    refused = client.post("/runs/refused/jira")
    assert refused.status_code == 409 and refused.json()["detail"] == "A ticket is already being created for this run."
    assert client.post("/runs/ok/jira").json() == {"jira_issue_key": "KAN-10", "jira_error": None}
