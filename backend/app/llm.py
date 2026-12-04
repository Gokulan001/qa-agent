import logging
import os

import anthropic
import httpx
from dotenv import load_dotenv
from langchain_anthropic import ChatAnthropic
from langchain_core.exceptions import OutputParserException
from pydantic import ValidationError

load_dotenv()

# The SDK default is 10 minutes per attempt, so a hung provider would hold a run open for ~30 minutes.
LLM_TIMEOUT_SECONDS = float(os.getenv("LLM_TIMEOUT_SECONDS", "45"))
# The SDK retries timeouts, connection errors, 408/409/429 and 5xx with backoff. It never retries 400/401.
LLM_MAX_RETRIES = int(os.getenv("LLM_MAX_RETRIES", "2"))

llm = ChatAnthropic(
    model="claude-haiku-4-5",
    api_key=os.getenv("ANTHROPIC_API_KEY"),
    anthropic_api_url=os.getenv("ANTHROPIC_BASE_URL"),
    temperature=0,
    timeout=LLM_TIMEOUT_SECONDS,
    max_retries=LLM_MAX_RETRIES,
)

# Make the SDK's own "Retrying request to ... in N seconds" lines visible in the server log.
_retry_logger = logging.getLogger("anthropic._base_client")
if not _retry_logger.handlers:
    _retry_handler = logging.StreamHandler()
    _retry_handler.setFormatter(logging.Formatter("[LLM] %(message)s"))
    _retry_logger.addHandler(_retry_handler)
    _retry_logger.setLevel(logging.INFO)
    _retry_logger.propagate = False


class LLMCallError(RuntimeError):
    """An LLM call failed or returned an unusable answer. The message is written for users and shown in the error banner."""


def _describe(error: Exception) -> tuple[str, bool] | None:
    """Return (what went wrong, whether the SDK retries it), or None if this is not an LLM call failure."""
    if isinstance(error, anthropic.APITimeoutError):
        return f"the request timed out ({LLM_TIMEOUT_SECONDS:g}s limit)", True
    if isinstance(error, anthropic.APIConnectionError):
        return "the provider could not be reached", True
    if isinstance(error, (OutputParserException, ValidationError)):
        return "the answer did not match the expected format", False
    if isinstance(error, anthropic.APIStatusError):
        status = error.status_code
        retried = status in (408, 409, 429) or status >= 500
        hint = ""
        if status in (401, 403):
            what, hint = "the API key was rejected", ", check ANTHROPIC_API_KEY"
        elif status == 429:
            what = "the provider is rate-limiting requests"
        elif status >= 500:
            what = "the provider reported a server error"
        else:
            what = "the provider rejected the request"
        return f"{what} (HTTP {status}){hint}", retried
    return None


# Demo scenarios that simulate a provider outage, and the LLM calls they take down.
_DEMO_OUTAGE_NODES = {
    "LLM_OUTAGE": ("failure analyzer", "reporter"),  # after a real failing test: shows the rule-based fallback
    "PLANNER_OUTAGE": ("planner",),  # nothing can run: shows the Agent error state
}


def invoke_llm(runnable, messages, node: str, demo_scenario: str | None = None):
    """Run one LLM call. Provider failures and unusable answers become an LLMCallError; any other exception passes through."""
    try:
        if node in _DEMO_OUTAGE_NODES.get(demo_scenario, ()):
            # Demo: raise exactly what a real provider timeout raises, so the real error path runs.
            raise anthropic.APITimeoutError(request=httpx.Request("POST", "https://api.anthropic.com/v1/messages"))
        answer = runnable.invoke(messages)
    except Exception as error:
        described = _describe(error)
        if described is None:
            raise
        what, retried = described
        retry_note = f", retried up to {LLM_MAX_RETRIES} times" if retried and LLM_MAX_RETRIES else ""
        print(f"[LLM] {node} call failed ({type(error).__name__}): {error}")
        raise LLMCallError(f"{node} could not get an answer from the LLM provider: {what}{retry_note}") from error

    if answer is None:  # structured output returns None when the model makes no tool call
        print(f"[LLM] {node} call returned no structured answer")
        raise LLMCallError(f"{node} could not get an answer from the LLM provider: the answer was empty")
    return answer
