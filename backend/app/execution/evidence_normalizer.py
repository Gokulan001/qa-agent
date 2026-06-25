from datetime import datetime

from app.execution.evidence_classifier import classify_console, classify_network
from app.execution.security_sanitizer import sanitize
from app.models.schemas import (
  ConsoleLogArtifact,
  ExecutionEvidenceBundle,
  NetworkLogArtifact
)


def normalize_execution_evidence(evidence_collector):

  console_logs = [
    ConsoleLogArtifact(
      log_id=f"console_{index}",
      step_id=event["step_id"] or "setup",
      log_level=event["event_type"],
      message=sanitize(event["message"]),
      action_name=event["action_name"],
      timestamp=datetime.fromisoformat(event["timestamp"]),
      severity=classify_console(event["event_type"])
    )
    for index, event in enumerate(evidence_collector.console_events)
  ]

  page_error_logs = [
    ConsoleLogArtifact(
      log_id=f"pageerror_{index}",
      step_id=event["step_id"] or "setup",
      log_level="pageerror",
      message=sanitize(event["error"]),
      action_name=event["action_name"],
      timestamp=datetime.fromisoformat(event["timestamp"]),
      severity=classify_console("pageerror")
    )
    for index, event in enumerate(evidence_collector.page_errors)
  ]

  request_failure_logs = [
    NetworkLogArtifact(
      request_id=f"req_fail_{index}",
      step_id=event["step_id"] or "setup",
      request_url=sanitize(event["url"]),
      http_method=event["method"],
      status_code=0,
      request_payload=None,
      response_payload=sanitize(event["failure_reason"]),
      action_name=event["action_name"],
      timestamp=datetime.fromisoformat(event["timestamp"]),
      severity=classify_network(0, event["url"])
    )
    for index, event in enumerate(evidence_collector.failed_requests)
  ]

  response_failure_logs = [
    NetworkLogArtifact(
      request_id=f"resp_fail_{index}",
      step_id=event["step_id"] or "setup",
      request_url=sanitize(event["url"]),
      http_method=event["method"],
      status_code=event["status_code"],
      request_payload=None,
      response_payload=sanitize(event["status_text"]),
      action_name=event["action_name"],
      timestamp=datetime.fromisoformat(event["timestamp"]),
      severity=classify_network(event["status_code"], event["url"])
    )
    for index, event in enumerate(evidence_collector.failed_responses)
  ]

  return ExecutionEvidenceBundle(
    screenshots=[],
    console_logs=_deduplicate_console(console_logs + page_error_logs),
    network_logs=_deduplicate_network(request_failure_logs + response_failure_logs),
    trace_file_path=None,
    video_file_path=None
  )


def _deduplicate_console(logs: list[ConsoleLogArtifact]) -> list[ConsoleLogArtifact]:
  seen: dict[tuple, ConsoleLogArtifact] = {}
  for log in logs:
    key = (log.message, log.action_name, log.log_level)
    if key in seen:
      seen[key] = seen[key].model_copy(
        update={"occurrence_count": seen[key].occurrence_count + 1}
      )
    else:
      seen[key] = log
  return list(seen.values())


def _deduplicate_network(logs: list[NetworkLogArtifact]) -> list[NetworkLogArtifact]:
  seen: dict[tuple, NetworkLogArtifact] = {}
  for log in logs:
    key = (log.request_url, log.status_code, log.http_method, log.action_name)
    if key in seen:
      seen[key] = seen[key].model_copy(
        update={"occurrence_count": seen[key].occurrence_count + 1}
      )
    else:
      seen[key] = log
  return list(seen.values())
