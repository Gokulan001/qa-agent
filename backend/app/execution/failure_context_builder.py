from app.execution.security_sanitizer import clean_untrusted_text
from app.models.enums import SeverityLevel
from app.models.schemas import ExecutedActionResult, ExecutionEvidenceBundle, ValidationFailure

HIGH_SIGNAL_SEVERITIES = {SeverityLevel.CRITICAL, SeverityLevel.HIGH}
MAX_EVIDENCE_ITEMS = 10
MAX_MESSAGE_LENGTH = 200
MAX_PAYLOAD_LENGTH = 500
MAX_FIELD_LENGTH = 1000
MAX_ERROR_LENGTH = 3000  # Playwright call logs are long and carry the useful detail


def _clean_fields(item: dict, keys: tuple[str, ...], max_chars: int = MAX_FIELD_LENGTH) -> dict:
    for key in keys:
        if item.get(key):
            item[key] = clean_untrusted_text(item[key], max_chars)
    return item


def failed_assertion_for_prompt(failure: ValidationFailure) -> dict:
    """A failed assertion as a dict for a prompt. The page text inside it is cleaned."""
    return _clean_fields(failure.model_dump(mode="json"), ("expected_value", "actual_value", "failure_reason"))


def failed_step_for_prompt(result: ExecutedActionResult) -> dict:
    """A failed step as a dict for a prompt. Error messages can contain page text, so they are cleaned."""
    item = _clean_fields(result.model_dump(mode="json"), ("execution_message", "error_message"), MAX_ERROR_LENGTH)
    item["recovery_attempts"] = [_clean_fields(attempt, ("error_message",), MAX_ERROR_LENGTH) for attempt in item.get("recovery_attempts", [])]
    return item


def build_evidence_context(bundle: ExecutionEvidenceBundle) -> str:
    high_network = [
        log for log in bundle.network_logs
        if log.severity in HIGH_SIGNAL_SEVERITIES
    ]
    high_console = [
        log for log in bundle.console_logs
        if log.severity in HIGH_SIGNAL_SEVERITIES
    ]

    if not high_network and not high_console:
        return "No high-signal browser evidence captured."

    lines = []
    seen = set()

    # Network failures first — highest diagnostic value
    for log in high_network:
        if len(lines) >= MAX_EVIDENCE_ITEMS:
            break
        key = f"{log.request_url}|{log.status_code}"
        if key in seen:
            continue
        seen.add(key)
        status_str = str(log.status_code) if log.status_code > 0 else "NETWORK FAILURE"
        detail = f" ({clean_untrusted_text(log.response_payload, MAX_PAYLOAD_LENGTH)})" if log.response_payload else ""
        lines.append(
            f"  [{log.severity}] [{log.action_name} | {log.step_id}]"
            f" {log.http_method} {clean_untrusted_text(log.request_url, MAX_FIELD_LENGTH)} → {status_str}{detail}"
        )

    # Console errors after network
    for log in high_console:
        if len(lines) >= MAX_EVIDENCE_ITEMS:
            break
        key = log.message[:100]
        if key in seen:
            continue
        seen.add(key)
        msg = clean_untrusted_text(log.message, MAX_MESSAGE_LENGTH)
        lines.append(
            f"  [{log.severity}] [{log.action_name} | {log.step_id}]"
            f" {log.log_level.upper()}: {msg}"
        )

    return "\n".join(lines)
