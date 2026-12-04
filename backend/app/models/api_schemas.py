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
    FAILED = "FAILED"  # the test ran and found a bug in the app under test
    ERROR = "ERROR"  # the agent itself crashed (LLM, provider or infrastructure), so there is no verdict on the app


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
class RunError(BaseModel):
    node: str | None = None
    message: str
    resumable: bool = False  # the run can continue from its last checkpoint (POST /runs/{id}/resume)


class FallbackNotice(BaseModel):
    node: str  # the node whose LLM call failed and used a rule-based fallback
    reason: str


class ReplayInfo(BaseModel):
    run_id: str  # the run this one was replayed from
    stage: str  # "execution" or "analysis"


class RunDetail(BaseModel):
    summary: RunSummary
    execution_plan: TestExecutionPlan | None = None
    step_results: list[StepVerificationResult] = []
    evidence: EvidenceView | None = None
    failure_analysis: FailureAnalysisReport | None = None
    qa_report: StructuredQAReport | None = None
    review_decision: HumanReviewDecision | None = None
    jira_issue_url: str | None = None
    jira_error: str | None = None
    fallbacks: list[FallbackNotice] = []
    replay: ReplayInfo | None = None
    error: RunError | None = None


# ---------------------------------------
# Dashboard cards  — GET /stats
# ---------------------------------------
class DashboardStats(BaseModel):
    total_runs: int
    passed: int
    failed: int
    errored: int
    recovered: int
    pending_reviews: int
    jira_tickets: int
