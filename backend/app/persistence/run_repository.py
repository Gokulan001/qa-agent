from datetime import datetime

from sqlalchemy import select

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
      "recovered": sum(1 for r in all_runs if r.recovered),
      "pending_reviews": sum(1 for r in all_runs if r.review_status == "PENDING"),
      "jira_tickets": sum(1 for r in all_runs if r.jira_issue_key is not None)
    }