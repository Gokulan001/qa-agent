"""Provider failures become short, human-readable LLMCallErrors; everything else passes through untouched."""

import anthropic
import httpx
import pytest
from langchain_core.exceptions import OutputParserException
from pydantic import ValidationError

from app import llm as llm_module
from app.llm import LLMCallError, invoke_llm
from app.models.schemas import StructuredQAReport

_REQUEST = httpx.Request("POST", "https://api.anthropic.com/v1/messages")


def _status_error(cls, status: int):
    return cls("provider said no", response=httpx.Response(status, request=_REQUEST), body=None)


class _Raises:
    def __init__(self, error):
        self.error = error
        self.calls = 0

    def invoke(self, messages):
        self.calls += 1
        raise self.error


class _Returns:
    def invoke(self, messages):
        return "answer"


@pytest.mark.parametrize("error, expected, retried", [
    (anthropic.APITimeoutError(request=_REQUEST), "timed out", True),
    (anthropic.APIConnectionError(request=_REQUEST), "could not be reached", True),
    (_status_error(anthropic.RateLimitError, 429), "rate-limiting requests (HTTP 429)", True),
    (_status_error(anthropic.InternalServerError, 529), "server error (HTTP 529)", True),
    (_status_error(anthropic.AuthenticationError, 401), "API key was rejected (HTTP 401), check ANTHROPIC_API_KEY", False),
    (_status_error(anthropic.BadRequestError, 400), "rejected the request (HTTP 400)", False),
])
def test_provider_errors_are_readable_and_mention_retries_only_when_the_sdk_retries(error, expected, retried):
    with pytest.raises(LLMCallError) as raised:
        invoke_llm(_Raises(error), [], node="planner")

    message = str(raised.value)
    assert message.startswith("planner could not get an answer from the LLM provider")
    assert expected in message
    assert ("retried up to" in message) is retried
    assert raised.value.__cause__ is error


def test_non_provider_errors_pass_through_unchanged():
    error = ValueError("schema validation failed")
    with pytest.raises(ValueError) as raised:
        invoke_llm(_Raises(error), [], node="reporter")
    assert raised.value is error


def test_successful_call_returns_the_answer():
    assert invoke_llm(_Returns(), [], node="planner") == "answer"


class _ReturnsNothing:
    def invoke(self, messages):
        return None


def test_an_empty_structured_answer_is_reported_instead_of_crashing_later():
    with pytest.raises(LLMCallError, match="the answer was empty"):
        invoke_llm(_ReturnsNothing(), [], node="failure analyzer")


def _validation_error() -> ValidationError:
    try:
        StructuredQAReport.model_validate({})
    except ValidationError as error:
        return error


@pytest.mark.parametrize("error", [OutputParserException("not valid JSON"), _validation_error()])
def test_malformed_answers_become_readable_errors_and_are_not_retried(error):
    with pytest.raises(LLMCallError) as raised:
        invoke_llm(_Raises(error), [], node="reporter")

    assert "did not match the expected format" in str(raised.value)
    assert "retried" not in str(raised.value)


def test_demo_outage_fails_like_a_real_timeout_without_calling_the_provider():
    runnable = _Raises(RuntimeError("must not be reached"))
    with pytest.raises(LLMCallError, match="timed out"):
        invoke_llm(runnable, [], node="failure analyzer", demo_scenario="LLM_OUTAGE")
    assert runnable.calls == 0


def test_other_demo_scenarios_do_not_touch_the_llm_call():
    assert invoke_llm(_Returns(), [], node="failure analyzer", demo_scenario="CHECKOUT_FAILURE") == "answer"


def test_each_outage_demo_takes_down_only_its_own_calls():
    # LLM_OUTAGE: a real test runs, then analysis and report fail; the planner must still work.
    assert invoke_llm(_Returns(), [], node="planner", demo_scenario="LLM_OUTAGE") == "answer"
    # PLANNER_OUTAGE: only the planner fails.
    with pytest.raises(LLMCallError, match="planner could not get an answer"):
        invoke_llm(_Returns(), [], node="planner", demo_scenario="PLANNER_OUTAGE")
    assert invoke_llm(_Returns(), [], node="failure analyzer", demo_scenario="PLANNER_OUTAGE") == "answer"
    for node in ("failure analyzer", "reporter"):
        with pytest.raises(LLMCallError, match="timed out"):
            invoke_llm(_Returns(), [], node=node, demo_scenario="LLM_OUTAGE")


def test_retries_are_not_mentioned_when_retries_are_disabled(monkeypatch):
    monkeypatch.setattr(llm_module, "LLM_MAX_RETRIES", 0)
    with pytest.raises(LLMCallError) as raised:
        invoke_llm(_Raises(anthropic.APITimeoutError(request=_REQUEST)), [], node="planner")
    assert "retried" not in str(raised.value)
