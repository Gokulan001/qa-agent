import asyncio
from datetime import datetime

from playwright.async_api import BrowserContext, ConsoleMessage, Page, Request, Response

from app.execution.runtime_context import RuntimeExecutionContext


# ---------------------------------------
# Runtime Evidence Store
# ---------------------------------------

class RuntimeEvidenceCollector:

  def __init__(self):
    self.console_events = []      # store normalized console events
    self.page_errors = []         # store normalized javascript/page errors
    self.failed_requests = []     # store failed network requests
    self.failed_responses = []    # store failed API responses (4xx/5xx)

# ---------------------------------------
# Console Event Listener
# ---------------------------------------
def handle_console_event(
        console_message: ConsoleMessage, 
        runtime_context: RuntimeExecutionContext, 
        collector: RuntimeEvidenceCollector
    ):

    ignored_messages = [
        "Download the React DevTools",
        "[HMR]",
        'has "fill" but is missing "sizes" prop',
        "has either width or height modified",
        "scroll-behavior: smooth",
        "container has a non-static position",
        "[Fast Refresh]"
    ]

    message_text = console_message.text
    if any(ignored_message in message_text for ignored_message in ignored_messages):
        return
    
    normalized_event = {
        "event_type": console_message.type,
        "message": message_text,
        "step_id": runtime_context.current_step_id,
        "action_name": runtime_context.current_action_name,
        "url": runtime_context.current_url,
        "timestamp": datetime.now().isoformat()
    }

    collector.console_events.append(normalized_event)
    
    print(f"[Console] {console_message.type}: {console_message.text}")


# ---------------------------------------
# JavaScript Exception Listener
# ---------------------------------------

def handle_page_error(
        page_error: Exception, 
        runtime_context: RuntimeExecutionContext, 
        collector: RuntimeEvidenceCollector
    ):
    normalized_error = {
        "error": str(page_error),
        "step_id": runtime_context.current_step_id,
        "action_name": runtime_context.current_action_name,
        "url": runtime_context.current_url,
        "timestamp": datetime.now().isoformat()
    }

    collector.page_errors.append(normalized_error)

    print(f"[Page Error] {str(page_error)}")

# ---------------------------------------
# Failed Request Listener
# ---------------------------------------
def handle_request_failed(
    request: Request,
    runtime_context: RuntimeExecutionContext,
    collector: RuntimeEvidenceCollector
):
    
    ignored_request_patterns = [
        ".mp4",
        "webpack",
        "hot-update",
        "sockjs",
        "__next",
        "_next/image",
        "favicon",
        "_rsc="
    ]

    request_url = request.url

    if any(ignored_pattern in request_url for ignored_pattern in ignored_request_patterns):
        return
    
    failure_reason = None
    if request.failure:
        failure_reason = request.failure
        
    normalised_request_failure = {
        "url": request.url,
        "method": request.method,
        "resource_type": request.resource_type,
        "failure_reason": failure_reason,
        "step_id": runtime_context.current_step_id,
        "action_name": runtime_context.current_action_name,
        "timestamp": datetime.now().isoformat()
    }

    collector.failed_requests.append(normalised_request_failure)

    print(f"[Request Failed] {request.url}")

# ---------------------------------------
# Failed Response Listener
# ---------------------------------------

async def handle_response_received(
    response: Response,
    runtime_context: RuntimeExecutionContext,
    collector: RuntimeEvidenceCollector
):
    if response.status < 400:
        return

    body_text = None
    try:
        raw = await response.body()
        body_text = raw.decode("utf-8", errors="replace")[:300]
    except Exception:
        body_text = response.status_text

    normalised_response_failure = {
        "url": response.url,
        "method": response.request.method,
        "status_code": response.status,
        "status_text": body_text or response.status_text,
        "step_id": runtime_context.current_step_id,
        "action_name": runtime_context.current_action_name,
        "timestamp": datetime.now().isoformat()
    }

    collector.failed_responses.append(normalised_response_failure)

    print(f"[Response Failed] {response.status} {response.url} — {body_text or ''}")


# ---------------------------------------
# Listener Registration
# ---------------------------------------

def register_observability_listeners(
    page: Page,
    context: BrowserContext,
    runtime_context: RuntimeExecutionContext,
    collector: RuntimeEvidenceCollector
):
    """
    Centralized Playwright listener registration.

    Important architecture rule:
    executor owns observability lifecycle.

    Actions must NEVER register listeners.
    """

    page.on(
        "console",
        lambda message: handle_console_event(
            console_message=message,
            runtime_context=runtime_context,
            collector=collector
        )
    )

    page.on(
        "pageerror",
        lambda error: handle_page_error(
            page_error=error,
            runtime_context=runtime_context,
            collector=collector
        )
    )

    page.on(
        "requestfailed",
        lambda request: handle_request_failed(
            request=request,
            runtime_context=runtime_context,
            collector=collector
        )
    )

    page.on(
        "response",
        lambda response: asyncio.ensure_future(handle_response_received(
            response=response,
            runtime_context=runtime_context,
            collector=collector
        ))
    )

    print("\nObservability listeners registered\n")