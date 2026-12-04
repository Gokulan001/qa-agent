// API DTOs — mirror the FastAPI Pydantic models EXACTLY. Timestamps are ISO strings.
import type {
  ArtifactType,
  FailureCategory,
  FailureType,
  HumanReviewAction,
  RecoveryStrategy,
  ReplayStage,
  RunExecutionStatus,
  RunReviewStatus,
  SeverityLevel,
  StepExecutionStatus,
} from "./enums";

export interface ActionParameter {
  key: string;
  value: string | number | boolean;
}

export interface PlannedActionStep {
  step_id: string;
  sequence_number: number;
  action_name: string;
  action_description: string;
  parameters: ActionParameter[];
  expected_result: string;
}

export interface TestExecutionPlan {
  plan_id: string;
  test_goal: string;
  planned_steps: PlannedActionStep[];
  flow_template_keys: string[];
  created_at: string;
}

export interface ValidationFailure {
  assertion_id: string;
  failed_step_id: string;
  expected_value: string;
  actual_value: string;
  failure_reason: string;
}

export interface ScreenshotArtifact {
  artifact_id: string;
  step_id: string;
  /** Server-side path — the frontend MUST ignore this and use artifact_id. */
  file_path: string;
  captured_at: string;
}

export interface RecoveryAttempt {
  attempt_number: number;
  failure_type: FailureType;
  strategy_used: RecoveryStrategy;
  success: boolean;
  duration_ms: number;
  error_message: string | null;
  timestamp: string;
}

export interface StepVerificationResult {
  step_id: string;
  action_name: string;
  execution_status: StepExecutionStatus;
  execution_message: string | null;
  executed_assertions: string[];
  passed_assertion_keys: string[];
  failed_assertions: ValidationFailure[];
  screenshots: ScreenshotArtifact[];
  started_at: string;
  completed_at: string;
  /** NOT in the live API today — present in mocks, and after the optional backend seam. */
  recovery_attempts?: RecoveryAttempt[];
}

export interface ConsoleLogArtifact {
  log_id: string;
  step_id: string;
  log_level: string;
  message: string;
  timestamp: string;
  action_name: string | null;
  severity: SeverityLevel | null;
  occurrence_count: number;
}

export interface NetworkLogArtifact {
  request_id: string;
  step_id: string;
  request_url: string;
  http_method: string;
  status_code: number;
  request_payload: string | null;
  response_payload: string | null;
  timestamp: string;
  action_name: string | null;
  severity: SeverityLevel | null;
  occurrence_count: number;
}

export interface ArtifactSummary {
  artifact_id: string;
  type: ArtifactType;
  name: string;
  step_id: string | null;
  captured_at: string | null;
}

export interface EvidenceView {
  screenshots: ArtifactSummary[];
  console_logs: ConsoleLogArtifact[];
  network_logs: NetworkLogArtifact[];
  trace: ArtifactSummary | null;
  video: ArtifactSummary | null;
}

export interface FailureAnalysisReport {
  analysis_id: string;
  root_cause_summary: string;
  technical_explanation: string;
  business_impact: string;
  severity_level: SeverityLevel;
  probable_failure_reason: string;
  generated_at: string;
  failure_category: FailureCategory;
  failed_step_id: string | null;
  recommended_next_action: string;
  reasoning: string | null;
}

export interface StructuredQAReport {
  report_id: string;
  issue_summary: string;
  reproduction_steps: string[];
  expected_behavior: string;
  actual_behavior: string;
  severity_level: SeverityLevel;
  evidence_summary: string;
  recommended_fix: string;
  generated_at: string;
}

export interface HumanReviewDecision {
  review_action: HumanReviewAction;
  reviewer_comments: string;
  rerun_required: boolean;
  rerun_scope: string | null;
  submitted_at: string;
}

export interface RunSummary {
  run_id: string;
  test_name: string;
  user_instruction: string;
  execution_status: RunExecutionStatus;
  review_status: RunReviewStatus;
  recovered: boolean;
  recovery_count: number;
  severity: SeverityLevel | null;
  jira_issue_key: string | null;
  started_at: string;
  completed_at: string | null;
  duration_ms: number | null;
}

export interface RunError {
  node: string | null;
  message: string;
  /** The run can continue from its last checkpoint (POST /runs/{id}/resume). */
  resumable?: boolean;
}

/** An LLM step (failure analysis or report) that failed and used a rule-based fallback. */
export interface FallbackNotice {
  node: string;
  reason: string;
}

/** Set on a replayed run: the run it was started from and the stage it started at. */
export interface ReplayInfo {
  run_id: string;
  stage: ReplayStage;
}

export interface RunDetail {
  summary: RunSummary;
  execution_plan: TestExecutionPlan | null;
  step_results: StepVerificationResult[];
  evidence: EvidenceView | null;
  failure_analysis: FailureAnalysisReport | null;
  qa_report: StructuredQAReport | null;
  review_decision: HumanReviewDecision | null;
  /** LLM steps that used a rule-based fallback. The test result itself is still real. */
  fallbacks?: FallbackNotice[];
  /** Why the Jira ticket could not be created. The test result itself is still real. */
  jira_error?: string | null;
  replay?: ReplayInfo | null;
  /** Set when the agent itself crashed (execution_status ERROR). */
  error?: RunError | null;
}

export interface DashboardStats {
  total_runs: number;
  passed: number;
  failed: number;
  errored: number;
  recovered: number;
  pending_reviews: number;
  jira_tickets: number;
}

export interface StartRunResponse {
  run_id: string;
}

export interface HealthResponse {
  status: string;
}
