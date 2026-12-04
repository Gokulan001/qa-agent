import type { VisualStatus } from "@/lib/derive/timelineStatus";
import { stepVisualStatus } from "@/lib/derive/timelineStatus";
import type { RecoveryAttempt, RunDetail, StepVerificationResult } from "@/types/api";

import type { StageKind } from "./stationConfig";

export interface JourneyStage {
  kind: StageKind;
  label: string;
  status: VisualStatus;
  detail?: string;
}

/** The macro LangGraph journey — used by Mission Control strip + Graph view. */
export function buildJourney(detail: RunDetail): JourneyStage[] {
  const steps = detail.step_results;
  const anyFail = steps.some((s) => s.execution_status === "FAILED");
  const anyRunning = steps.some((s) => s.execution_status === "RUNNING");
  const anyAssertionFail = steps.some((s) => s.failed_assertions.length > 0);
  const allDone =
    steps.length > 0 &&
    steps.every((s) => s.execution_status === "COMPLETED" || s.execution_status === "PASSED");

  const stages: JourneyStage[] = [];

  if (detail.execution_plan) {
    stages.push({
      kind: "planner",
      label: "Planner",
      status: "pass",
      detail: `${detail.execution_plan.planned_steps.length} steps`,
    });
  }

  stages.push({
    kind: "executor",
    label: "Executor",
    status: anyFail ? "fail" : anyRunning ? "running" : allDone ? "pass" : "pending",
    detail: `${steps.length} executed`,
  });

  stages.push({
    kind: "validation",
    label: "Validation",
    status: anyAssertionFail ? "fail" : anyRunning ? "pending" : allDone ? "pass" : "pending",
  });

  if (detail.summary.recovery_count > 0) {
    stages.push({
      kind: "recovery",
      label: "Recovery",
      status: "recovery",
      detail: `${detail.summary.recovery_count} attempts`,
    });
  }

  if (detail.failure_analysis) {
    stages.push({
      kind: "analysis",
      label: "Analysis",
      status: "fail",
      detail: detail.failure_analysis.failure_category.replace(/_/g, " ").toLowerCase(),
    });
  }

  if (detail.qa_report) {
    stages.push({ kind: "reporter", label: "Reporter", status: "pass" });
  }

  return stages;
}

// ---- Detailed vertical timeline (used by Run Detail page, P5) ----

export type StationKind = StageKind | "terminal";

export interface TimelineStation {
  id: string;
  kind: StationKind;
  status: VisualStatus;
  title: string;
  subtitle?: string;
  durationMs?: number | null;
  step?: StepVerificationResult;
  recovery?: RecoveryAttempt[];
  /** Aggregate recovery count when per-attempt detail is unavailable. */
  aggregateRecovery?: number;
}

function durationOf(start: string, end: string): number {
  return new Date(end).getTime() - new Date(start).getTime();
}

export interface TimelineModel {
  stations: TimelineStation[];
}

export function buildTimeline(detail: RunDetail): TimelineModel {
  const stations: TimelineStation[] = [];

  if (detail.execution_plan) {
    stations.push({
      id: "planner",
      kind: "planner",
      status: "pass",
      title: "Planner",
      subtitle: detail.execution_plan.test_goal,
    });
  }

  for (const step of detail.step_results) {
    // A step "fails" if its action threw, a post-action assertion failed, or the
    // analyzer pinned the failure here — NOT just on execution_status. The action
    // can run fine yet the verification (e.g. "item appears in cart") still fail.
    const assertionFailed = step.failed_assertions.length > 0;
    const isFailedStep =
      step.execution_status === "FAILED" ||
      assertionFailed ||
      detail.failure_analysis?.failed_step_id === step.step_id;

    const subtitle = isFailedStep
      ? (step.failed_assertions[0]?.failure_reason ??
        (detail.failure_analysis?.failed_step_id === step.step_id
          ? detail.failure_analysis.root_cause_summary
          : undefined) ??
        "Post-action verification failed")
      : (step.execution_message ?? undefined);

    stations.push({
      id: `exec-${step.step_id}`,
      kind: "executor",
      status: isFailedStep ? "fail" : stepVisualStatus(step.execution_status),
      title: step.action_name,
      subtitle,
      durationMs: durationOf(step.started_at, step.completed_at),
      step,
    });

    if (step.recovery_attempts && step.recovery_attempts.length > 0) {
      stations.push({
        id: `recovery-${step.step_id}`,
        kind: "recovery",
        status: "recovery",
        title: "Recovery",
        subtitle: `${step.recovery_attempts.length} attempt${step.recovery_attempts.length > 1 ? "s" : ""} on ${step.action_name}`,
        recovery: step.recovery_attempts,
      });
    }
  }

  // Aggregate recovery station when the API didn't expose per-attempt detail.
  const hasDetailedRecovery = detail.step_results.some(
    (s) => s.recovery_attempts && s.recovery_attempts.length > 0,
  );
  if (!hasDetailedRecovery && detail.summary.recovery_count > 0) {
    stations.push({
      id: "recovery-aggregate",
      kind: "recovery",
      status: "recovery",
      title: "Recovery",
      subtitle: `${detail.summary.recovery_count} recovery attempts — per-attempt detail unavailable`,
      aggregateRecovery: detail.summary.recovery_count,
    });
  }

  if (detail.failure_analysis) {
    stations.push({
      id: "analysis",
      kind: "analysis",
      status: "fail",
      title: "Failure Analysis",
      subtitle: detail.failure_analysis.root_cause_summary,
    });
  }

  if (detail.qa_report) {
    stations.push({
      id: "reporter",
      kind: "reporter",
      status: "pass",
      title: "Reporter",
      subtitle: detail.qa_report.issue_summary,
    });
  }

  const { execution_status, jira_issue_key } = detail.summary;
  if (execution_status !== "RUNNING") {
    const isError = execution_status === "ERROR";
    stations.push({
      id: "terminal",
      kind: "terminal",
      status: isError ? "error" : execution_status === "FAILED" ? "fail" : "pass",
      title: isError ? "Agent error" : execution_status === "FAILED" ? "Reported" : "Completed",
      subtitle: isError
        ? detail.error?.node ?? undefined
        : jira_issue_key
          ? `Jira ${jira_issue_key}`
          : detail.jira_error
            ? "Jira ticket not created"
            : undefined,
    });
  }

  return { stations };
}
