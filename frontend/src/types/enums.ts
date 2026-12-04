// Mirrors backend enums. Two DISTINCT status unions — never conflate (see plan).
export type SeverityLevel = "LOW" | "MEDIUM" | "HIGH" | "CRITICAL";

/** Run-level status. PAUSED = waiting at human review. ERROR = the agent crashed (no verdict on the app). FAILED = the test ran and failed. */
export type RunExecutionStatus = "RUNNING" | "PAUSED" | "COMPLETED" | "FAILED" | "ERROR";

/** Step-level status (ExecutionStatus). Steps emit COMPLETED for success. */
export type StepExecutionStatus =
  | "PENDING"
  | "RUNNING"
  | "PASSED"
  | "COMPLETED"
  | "FAILED";

export type RunReviewStatus = "NOT_REQUIRED" | "PENDING" | "APPROVED" | "REJECTED";

export type ArtifactType = "SCREENSHOT" | "TRACE" | "VIDEO";

export type FailureCategory =
  | "EXECUTION_FAILURE"
  | "ASSERTION_FAILURE"
  | "NETWORK_FAILURE"
  | "UI_RENDER_FAILURE"
  | "ENVIRONMENT_FAILURE"
  | "TEST_DATA_FAILURE";

export type FailureType =
  | "TIMEOUT"
  | "ELEMENT_NOT_FOUND"
  | "STALE_ELEMENT"
  | "MODAL_BLOCKED"
  | "NAVIGATION_FAILURE"
  | "UNKNOWN";

export type RecoveryStrategy =
  | "wait_and_retry"
  | "scroll_and_retry"
  | "requery_locator_and_retry"
  | "dismiss_modal_and_retry"
  | "navigation_recovery"
  | "reload_and_retry";

export type HumanReviewAction =
  | "APPROVED"
  | "RERUN_EXECUTION"
  | "REPLAN_AND_RERUN"
  | "MODIFY_REPORT";

/** Where a replayed run starts: the saved plan again, or a new analysis of the saved result. */
export type ReplayStage = "execution" | "analysis";
