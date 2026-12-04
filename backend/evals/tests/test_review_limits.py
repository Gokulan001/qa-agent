"""A requested rerun or replan must really happen until its limit is reached, and only the review node applies the limit."""

from types import SimpleNamespace

import pytest

from app.graph import determine_human_review_route
from app.models.enums import HumanReviewAction
from app.nodes import human_review as review_module


def _route(action: HumanReviewAction, reruns: int = 0) -> str:
    state = {"human_review_decision": SimpleNamespace(review_action=action), "rerun_attempt_count": reruns}
    return determine_human_review_route(state)


@pytest.mark.parametrize("reruns", [0, 1, 2, 3])
def test_a_rerun_always_goes_back_to_the_executor(reruns):
    assert _route(HumanReviewAction.RERUN_EXECUTION, reruns) == "test_executor"


def test_replan_and_approval_are_routed_as_before():
    assert _route(HumanReviewAction.REPLAN_AND_RERUN) == "test_planner"
    assert _route(HumanReviewAction.APPROVED) == "jira_ticket_creator"


def _decide(monkeypatch, action: HumanReviewAction, **counts) -> HumanReviewAction:
    """Run the review node with a human who answers `action`, and return the action it records."""
    monkeypatch.setattr(review_module, "interrupt", lambda payload: {"action": action.value})
    monkeypatch.setattr(review_module, "mark_pending", lambda *args: None)
    monkeypatch.setattr(review_module, "publish", lambda *args: None)
    state = {"run_id": "r1", "structured_qa_report": SimpleNamespace(model_dump=lambda mode: {}), **counts}

    output = review_module.human_review_node(state, {"configurable": {"thread_id": "r1"}})
    return output["human_review_decision"].review_action


@pytest.mark.parametrize("reruns", range(review_module.MAX_RERUNS))
def test_a_rerun_below_the_limit_goes_ahead(monkeypatch, reruns):
    assert _decide(monkeypatch, HumanReviewAction.RERUN_EXECUTION, rerun_attempt_count=reruns) == HumanReviewAction.RERUN_EXECUTION


def test_a_rerun_past_the_limit_becomes_an_approval(monkeypatch):
    decision = _decide(monkeypatch, HumanReviewAction.RERUN_EXECUTION, rerun_attempt_count=review_module.MAX_RERUNS)
    assert decision == HumanReviewAction.APPROVED


@pytest.mark.parametrize("replans", range(review_module.MAX_REPLANS))
def test_a_replan_below_the_limit_goes_ahead(monkeypatch, replans):
    assert _decide(monkeypatch, HumanReviewAction.REPLAN_AND_RERUN, replan_attempt_count=replans) == HumanReviewAction.REPLAN_AND_RERUN


def test_a_replan_past_the_limit_becomes_an_approval(monkeypatch):
    decision = _decide(monkeypatch, HumanReviewAction.REPLAN_AND_RERUN, replan_attempt_count=review_module.MAX_REPLANS)
    assert decision == HumanReviewAction.APPROVED
