from datetime import datetime
from typing import Any

from langchain_protocol import TypedDict
from pydantic import BaseModel, Field

from app.models.enums import (
    AssertionType, ExecutionStatus, FailureCategory,
    HumanReviewAction, JiraIssueType, SeverityLevel,
    FailureType, RecoveryStrategy
)


class ActionParameter(BaseModel):
  key: str
  value: str | int | float | bool

class AssertionSpec(BaseModel):
  assertion_key: str
  assertion_type: AssertionType
  locator_key: str | None = None
  parameter_keys: list[str] = Field(default_factory=list)


# Planner Schemas
class PlannedActionStep(BaseModel):
  step_id: str
  sequence_number: int
  action_name: str
  action_description: str
  parameters: list[ActionParameter]
  expected_result: str

class ValidationAssertion(BaseModel):
  assertion_id: str
  assertion_type: AssertionType
  expected_value: str
  assertion_description: str

class TestExecutionPlan(BaseModel):
  plan_id: str
  test_goal: str
  planned_steps: list[PlannedActionStep]
  flow_template_keys: list[str] = []
  validation_assertions: list[ValidationAssertion] = Field(default_factory=list)  # Deprecated — replaced by Runtime Test Engine
  created_at: datetime

class RecoveryAttempt(BaseModel):
  attempt_number: int
  failure_type: FailureType
  strategy_used: RecoveryStrategy
  success: bool
  duration_ms: int
  error_message: str | None = None
  timestamp: datetime

# Execution Schemas
class ExecutedActionResult(BaseModel):
  step_id: str
  action_name: str
  execution_status: ExecutionStatus
  execution_message: str
  started_at: datetime
  completed_at: datetime
  retry_attempts: int
  error_message: str | None = None
  recovery_attempts: list[RecoveryAttempt] = []
  idempotency_check_performed: bool = False
  idempotency_check_passed: bool = False

# validation schemas
class ValidationFailure(BaseModel):
  assertion_id: str
  failed_step_id: str
  expected_value: str
  actual_value: str
  failure_reason: str

# Evidence Schemas
class ScreenshotArtifact(BaseModel):
  artifact_id: str
  step_id: str
  file_path: str
  captured_at: datetime

class StepVerificationResult(BaseModel):
  step_id: str
  action_name: str
  execution_status: ExecutionStatus
  execution_message: str | None = None
  executed_assertions: list[str] = Field(default_factory=list)
  passed_assertion_keys: list[str] = Field(default_factory=list)
  failed_assertions: list[ValidationFailure] = Field(default_factory=list)
  screenshots: list[ScreenshotArtifact] = Field(default_factory=list)
  recovery_attempts: list[RecoveryAttempt] = Field(default_factory=list)
  started_at: datetime
  completed_at: datetime

class ConsoleLogArtifact(BaseModel):
  log_id: str
  step_id: str
  log_level: str
  message: str
  timestamp: datetime
  action_name: str | None = None
  severity: SeverityLevel | None = None
  occurrence_count: int = 1

class NetworkLogArtifact(BaseModel):
  request_id: str
  step_id: str
  request_url: str
  http_method: str
  status_code: int
  request_payload: str | None = None
  response_payload: str | None = None
  timestamp: datetime
  action_name: str | None = None
  severity: SeverityLevel | None = None
  occurrence_count: int = 1

class ExecutionEvidenceBundle(BaseModel):
  screenshots: list[ScreenshotArtifact]
  console_logs: list[ConsoleLogArtifact]
  network_logs: list[NetworkLogArtifact]
  trace_file_path: str | None = None
  video_file_path: str | None = None

class TestValidationResult(BaseModel):
  validation_status: ExecutionStatus
  passed_assertions: list[str]
  failed_assertions: list[ValidationFailure]
  validation_summary: str
  validated_at: datetime

# Failure Analysis Schemas
class FailureAnalysisReport(BaseModel):
  analysis_id: str
  root_cause_summary: str
  technical_explanation: str
  business_impact: str
  severity_level: SeverityLevel
  probable_failure_reason: str
  generated_at: datetime
  failure_category: FailureCategory
  failed_step_id: str | None = None
  recommended_next_action: str
  reasoning: str | None = None  # extended thinking captured during analysis

# QA Report Schemas
class StructuredQAReport(BaseModel):
  report_id: str
  issue_summary: str
  reproduction_steps: list[str]
  expected_behavior: str
  actual_behavior: str
  severity_level: SeverityLevel
  evidence_summary: str
  recommended_fix: str
  generated_at: datetime

# Human Review Schemas
class HumanReviewDecision(BaseModel):
  review_action: HumanReviewAction
  reviewer_comments: str
  rerun_required: bool
  rerun_scope: str | None = None
  submitted_at: datetime

# Jira Schemas
class JiraIssuePayload(BaseModel):
  issue_type: JiraIssueType
  issue_summary: str
  issue_description: str
  issue_priority: SeverityLevel
  issue_labels: list[str]
  attached_artifacts: list[str]

# Agent Runtime State Schema
class QAAgentRuntimeState(TypedDict):
  run_id: str
  user_instruction: str
  demo_scenario: str | None
  current_execution_status: ExecutionStatus
  current_step_index: int
  rerun_attempt_count: int
  replan_attempt_count: int
  active_page: Any | None
  active_execution_plan: TestExecutionPlan | None
  executed_action_results: list[ExecutedActionResult]
  step_verification_results: list[StepVerificationResult]
  execution_evidence_bundle: ExecutionEvidenceBundle | None
  validation_result: TestValidationResult | None
  failure_analysis_report: FailureAnalysisReport | None
  structured_qa_report: StructuredQAReport | None
  llm_fallbacks: list[dict[str, str]]  # nodes whose LLM call failed and used a rule-based fallback
  replayed_from: dict[str, str] | None  # set on a replay: the original run id and the stage it started from
  human_review_decision: HumanReviewDecision | None
  jira_issue_payload: JiraIssuePayload | None
  jira_issue_key: str | None
  jira_issue_url: str | None
  jira_error: str | None  # why the ticket could not be created; the test result itself is still valid
  updated_at: datetime
  completed_at: datetime | None

class PlannerInputState(TypedDict):
  user_instruction: str
  run_id: str
  demo_scenario: str | None
