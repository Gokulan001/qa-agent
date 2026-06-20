from app.models.enums import SeverityLevel
from app.models.schemas import ExecutionEvidenceBundle

HIGH_SIGNAL_SEVERITIES = {SeverityLevel.CRITICAL, SeverityLevel.HIGH}
MAX_EVIDENCE_ITEMS = 10
MAX_MESSAGE_LENGTH = 200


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
        detail = f" ({log.response_payload})" if log.response_payload else ""
        lines.append(
            f"  [{log.severity}] [{log.action_name} | {log.step_id}]"
            f" {log.http_method} {log.request_url} → {status_str}{detail}"
        )

    # Console errors after network
    for log in high_console:
        if len(lines) >= MAX_EVIDENCE_ITEMS:
            break
        key = log.message[:100]
        if key in seen:
            continue
        seen.add(key)
        msg = log.message[:MAX_MESSAGE_LENGTH]
        lines.append(
            f"  [{log.severity}] [{log.action_name} | {log.step_id}]"
            f" {log.log_level.upper()}: {msg}"
        )

    return "\n".join(lines)
