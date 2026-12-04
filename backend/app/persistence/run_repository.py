from datetime import datetime

from sqlalchemy import select, update

from app.persistence.database import SessionLocal
from app.persistence.models import RunRecord
from app.models.api_schemas import RunExecutionStatus, RunReviewStatus


def create_run(run_id: str, test_name: str, user_instruction: str) -> None:
  """Called BEFORE ainvoke - the run appears as RUNNING immediately."""
  with SessionLocal() as session:
    record = RunRecord(
      run_id=run_id,
      test_name=test_name,
      user_instruction=user_instruction,
      execution_status=RunExecutionStatus.RUNNING.value,
      review_status=RunReviewStatus.NOT_REQUIRED.value,
      recovered=False,
      recovery_count=0,
      started_at=datetime.now()
    )
    session.add(record)
    session.commit()


def finalize_run(
    run_id: str,
    execution_status: RunExecutionStatus,
    review_status: RunReviewStatus,
    recovered: bool,
    recovery_count: int,
    severity: str | None,
    jira_issue_key: str | None,
    detail_json: dict,
) -> None:
  """Called AFTER ainvoke — fills in the terminal state + the heavy payload."""
  with SessionLocal() as session:
    record = session.scalar(select(RunRecord).where(RunRecord.run_id == run_id))
    if record is None:
      return
    
    record.execution_status = execution_status.value
    record.review_status = review_status.value
    record.recovered = recovered
    record.recovery_count = recovery_count
    record.severity = severity
    record.jira_issue_key = jira_issue_key
    record.detail_json = detail_json
    record.completed_at = datetime.now()
    record.duration_ms = int(
      (record.completed_at - record.started_at).total_seconds() * 1000
    )
    session.commit()


def mark_pending(run_id: str, detail_json: dict, recovery_count: int = 0) -> None:
  """Called by human_review_node before interrupt — run pauses, awaiting a decision.

  finalize_run is skipped while paused, so the recovery count must be stored here;
  otherwise the review panel reads the initial 0 while the timeline shows real attempts.
  """
  with SessionLocal() as session:
    record = session.scalar(select(RunRecord).where(RunRecord.run_id == run_id))
    if record is None:
      return
    record.execution_status = RunExecutionStatus.PAUSED.value
    record.review_status = RunReviewStatus.PENDING.value
    record.recovery_count = recovery_count
    record.detail_json = detail_json
    failure = detail_json.get("failure_analysis")
    if failure:
      record.severity = failure.get("severity_level")
    session.commit()


def list_active_runs() -> list[RunRecord]:
  """Runs that are not finished: RUNNING (a live task owns it) or PAUSED (waiting for a human, or being resumed)."""
  active = (RunExecutionStatus.RUNNING.value, RunExecutionStatus.PAUSED.value)
  with SessionLocal() as session:
    return list(session.scalars(select(RunRecord).where(RunRecord.execution_status.in_(active))))


def claim_for_resume(run_id: str) -> bool:
  """ERROR -> RUNNING in one atomic step. False if the run is not in ERROR (e.g. a second click already claimed it)."""
  with SessionLocal() as session:
    result = session.execute(
      update(RunRecord)
      .where(RunRecord.run_id == run_id, RunRecord.execution_status == RunExecutionStatus.ERROR.value)
      .values(execution_status=RunExecutionStatus.RUNNING.value, completed_at=None, duration_ms=None)
    )
    session.commit()
    return result.rowcount == 1


def update_jira_result(run_id: str, jira_issue_key: str | None, jira_issue_url: str | None, jira_error: str | None) -> None:
  """Store the outcome of a later ticket attempt on a finished run."""
  with SessionLocal() as session:
    record = session.scalar(select(RunRecord).where(RunRecord.run_id == run_id))
    if record is None:
      return
    record.jira_issue_key = jira_issue_key
    # A new dict, so the JSON column change is noticed
    record.detail_json = {**(record.detail_json or {}), "jira_issue_url": jira_issue_url, "jira_error": jira_error}
    session.commit()


def get_run(run_id: str) -> RunRecord | None:
  """Single run — for GET /runs/{id}."""
  with SessionLocal() as session:
    return session.scalar(select(RunRecord).where(RunRecord.run_id == run_id))
  

def list_runs() -> list[RunRecord]:
  """All runs, newest first — for GET /runs."""
  with SessionLocal() as session:
    return list(session.scalars(select(RunRecord).order_by(RunRecord.started_at.desc())))
  

def count_by_status() -> dict:
  """Raw counts for GET /stats."""
  with SessionLocal() as session:
    all_runs = list(session.scalars(select(RunRecord)))
    return {
      "total_runs": len(all_runs),
      "passed": sum(1 for r in all_runs if r.execution_status == "COMPLETED"),
      "failed": sum(1 for r in all_runs if r.execution_status == "FAILED"),
      "errored": sum(1 for r in all_runs if r.execution_status == "ERROR"),
      "recovered": sum(1 for r in all_runs if r.recovered),
      "pending_reviews": sum(1 for r in all_runs if r.review_status == "PENDING"),
      "jira_tickets": sum(1 for r in all_runs if r.jira_issue_key is not None)
    }