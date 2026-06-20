"""
API DTOs — response models for the dashboard frontend.

ARCHITECTURE RULE (locked):
  These are API response shapes ONLY. They are NOT database entities.
  SQLAlchemy ORM models live separately (app/persistence/models.py).
  The persistence layer maps ORM rows -> these DTOs before returning.

  The frontend NEVER sees filesystem paths. File-backed evidence
  (screenshots, traces, videos) is exposed as ArtifactSummary and
  fetched via GET /runs/{id}/artifacts/{artifact_id}.
"""

from datetime import datetime
from enum import Enum

from pydantic import BaseModel

from app.models.enums import SeverityLevel
from app.models.schemas import (
    ConsoleLogArtifact,
    FailureAnalysisReport,
    HumanReviewDecision,
    NetworkLogArtifact,
    StepVerificationResult,
    StructuredQAReport,
    TestExecutionPlan,
)


# ---------------------------------------
# Status — orthogonal dimensions, NOT one enum
# (When the DB layer is built, move these to enums.py so ORM + API share them.)
# ---------------------------------------
class RunExecutionStatus(str, Enum):
    RUNNING = "RUNNING"
    PAUSED = "PAUSED"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"


class RunReviewStatus(str, Enum):
    NOT_REQUIRED = "NOT_REQUIRED"
    PENDING = "PENDING"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"


class ArtifactType(str, Enum):
    SCREENSHOT = "SCREENSHOT"
    TRACE = "TRACE"
    VIDEO = "VIDEO"


# ---------------------------------------
# Artifact reference — file-backed evidence by id, never by path
# ---------------------------------------
class ArtifactSummary(BaseModel):
    artifact_id: str
    type: ArtifactType
    name: str
    step_id: str | None = None
    captured_at: datetime | None = None


# ---------------------------------------
# Runs list row  — GET /runs
# ---------------------------------------
class RunSummary(BaseModel):
    run_id: str
    test_name: str
    user_instruction: str
    execution_status: RunExecutionStatus
    review_status: RunReviewStatus
    recovered: bool
    recovery_count: int
    severity: SeverityLevel | None = None
    jira_issue_key: str | None = None
    started_at: datetime
    completed_at: datetime | None = None
    duration_ms: int | None = None


# ---------------------------------------
# Evidence view  — GET /runs/{id}/evidence
# File-backed -> ArtifactSummary. Inline data -> sent as-is.
# ---------------------------------------
class EvidenceView(BaseModel):
    screenshots: list[ArtifactSummary] = []
    console_logs: list[ConsoleLogArtifact] = []
    network_logs: list[NetworkLogArtifact] = []
    trace: ArtifactSummary | None = None
    video: ArtifactSummary | None = None


# ---------------------------------------
# Run detail  — GET /runs/{id}  (timeline / hero page)
# Composes the summary + the nested objects that already exist in schemas.py
# ---------------------------------------
class RunDetail(BaseModel):
    summary: RunSummary
    execution_plan: TestExecutionPlan | None = None
    step_results: list[StepVerificationResult] = []
    evidence: EvidenceView | None = None
    failure_analysis: FailureAnalysisReport | None = None
    qa_report: StructuredQAReport | None = None
    review_decision: HumanReviewDecision | None = None
    jira_issue_url: str | None = None


# ---------------------------------------
# Dashboard cards  — GET /stats
# ---------------------------------------
class DashboardStats(BaseModel):
    total_runs: int
    passed: int
    failed: int
    recovered: int
    pending_reviews: int
    jira_tickets: int
