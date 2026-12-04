from app.execution.security_sanitizer import sanitize
from app.models.enums import ExecutionStatus
from app.models.api_schemas import (
    ArtifactSummary,
    ArtifactType,
    EvidenceView,
    RunDetail,
    RunExecutionStatus,
    RunReviewStatus,
    RunSummary,
)
from app.persistence.models import RunRecord

MAX_ERROR_MESSAGE_CHARS = 500

# Re-running this node could file a second Jira ticket (it has no idempotency key), so a run that stopped there is not resumable.
NOT_RESUMABLE_NODES = ("jira_ticket_creator",)


# ---------------------------------------
# DB -> API  (used by GET endpoints)
# ---------------------------------------
def record_to_summary(record: RunRecord) -> RunSummary:
    """One DB row -> the lightweight list-row DTO."""
    return RunSummary(
        run_id=record.run_id,
        test_name=record.test_name,
        user_instruction=record.user_instruction,
        execution_status=RunExecutionStatus(record.execution_status),
        review_status=RunReviewStatus(record.review_status),
        recovered=record.recovered,
        recovery_count=record.recovery_count,
        severity=record.severity,
        jira_issue_key=record.jira_issue_key,
        started_at=record.started_at,
        completed_at=record.completed_at,
        duration_ms=record.duration_ms,
    )


def evidence_to_view(evidence: dict | None) -> EvidenceView | None:
    """Raw evidence (has file paths) -> EvidenceView (paths stripped, ids only)."""
    if not evidence:
        return None

    screenshots = [
        ArtifactSummary(
            artifact_id=s["artifact_id"],
            type=ArtifactType.SCREENSHOT,
            name=s["file_path"].split("/")[-1],
            step_id=s.get("step_id"),
            captured_at=s.get("captured_at"),
        )
        for s in evidence.get("screenshots", [])
    ]

    trace = None
    if evidence.get("trace_file_path"):
        trace = ArtifactSummary(
            artifact_id="trace",
            type=ArtifactType.TRACE,
            name=evidence["trace_file_path"].split("/")[-1],
        )

    video = None
    if evidence.get("video_file_path"):
        video = ArtifactSummary(
            artifact_id="video",
            type=ArtifactType.VIDEO,
            name=evidence["video_file_path"].split("/")[-1],
        )

    return EvidenceView(
        screenshots=screenshots,
        console_logs=evidence.get("console_logs", []),
        network_logs=evidence.get("network_logs", []),
        trace=trace,
        video=video,
    )


def record_to_detail(record: RunRecord) -> RunDetail:
    """One DB row + its detail_json blob -> the full detail DTO."""
    dj = record.detail_json or {}
    return RunDetail(
        summary=record_to_summary(record),
        execution_plan=dj.get("execution_plan"),
        step_results=dj.get("step_results", []),
        evidence=evidence_to_view(dj.get("evidence")),
        failure_analysis=dj.get("failure_analysis"),
        qa_report=dj.get("qa_report"),
        review_decision=dj.get("review_decision"),
        jira_issue_url=dj.get("jira_issue_url"),
        jira_error=dj.get("jira_error"),
        fallbacks=dj.get("fallbacks", []),
        replay=dj.get("replay"),
        error=dj.get("agent_error"),
    )


# ---------------------------------------
# Graph state -> DB fields  (used by finalize_run)
# ---------------------------------------
def build_detail_payload(state: dict) -> dict:
    """The nested tree we store in detail_json (raw evidence, paths kept server-side)."""
    def dump(obj):
        return obj.model_dump(mode="json") if obj is not None else None

    # Recovery attempts live on executed_action_results — attach them to the
    # matching step_results so the API (and timeline) can show per-attempt detail.
    recovery_by_step: dict[str, list] = {
        r.step_id: [a.model_dump(mode="json") for a in r.recovery_attempts]
        for r in (state.get("executed_action_results") or [])
        if r.recovery_attempts
    }

    step_results = []
    for s in state.get("step_verification_results") or []:
        step_dict = s.model_dump(mode="json")
        if s.step_id in recovery_by_step:
            step_dict["recovery_attempts"] = recovery_by_step[s.step_id]
        step_results.append(step_dict)

    return {
        "execution_plan": dump(state.get("active_execution_plan")),
        "step_results": step_results,
        "evidence": dump(state.get("execution_evidence_bundle")),
        "failure_analysis": dump(state.get("failure_analysis_report")),
        "qa_report": dump(state.get("structured_qa_report")),
        "review_decision": dump(state.get("human_review_decision")),
        "jira_issue_url": state.get("jira_issue_url"),
        "jira_error": state.get("jira_error"),
        "fallbacks": state.get("llm_fallbacks") or [],
        "replay": state.get("replayed_from"),
    }


def count_recovery_attempts(state: dict) -> int:
    """Total recovery attempts across all executed steps. Used at pause and at finalize."""
    results = state.get("executed_action_results") or []
    return sum(len(r.recovery_attempts) for r in results)


def state_to_finalize(state: dict) -> dict:
    """Final graph state -> kwargs for finalize_run()."""
    validation = state.get("validation_result")
    failed = bool(validation and validation.validation_status == ExecutionStatus.FAILED)
    execution_status = RunExecutionStatus.FAILED if failed else RunExecutionStatus.COMPLETED

    recovery_count = count_recovery_attempts(state)
    recovered = recovery_count > 0 and not failed

    review_decision = state.get("human_review_decision")
    review_status = RunReviewStatus.APPROVED if review_decision else RunReviewStatus.NOT_REQUIRED

    failure_analysis = state.get("failure_analysis_report")
    severity = failure_analysis.severity_level.value if failure_analysis else None

    return {
        "execution_status": execution_status,
        "review_status": review_status,
        "recovered": recovered,
        "recovery_count": recovery_count,
        "severity": severity,
        "jira_issue_key": state.get("jira_issue_key"),
        "detail_json": build_detail_payload(state),
    }


def error_to_finalize(state: dict | None, failed_node: str | None, error: Exception) -> dict:
    """Crashed graph -> kwargs for finalize_run(). Keeps whatever the run produced before it crashed."""
    state = state or {}
    try:
        detail = build_detail_payload(state)
    except Exception:
        detail = {}
    message = sanitize(f"{type(error).__name__}: {error}")[:MAX_ERROR_MESSAGE_CHARS]
    resumable = failed_node is not None and failed_node not in NOT_RESUMABLE_NODES
    detail["agent_error"] = {"node": failed_node, "message": message, "resumable": resumable}

    return {
        "execution_status": RunExecutionStatus.ERROR,
        "review_status": RunReviewStatus.NOT_REQUIRED,
        "recovered": False,
        "recovery_count": count_recovery_attempts(state),
        "severity": None,
        "jira_issue_key": state.get("jira_issue_key"),
        "detail_json": detail,
    }
