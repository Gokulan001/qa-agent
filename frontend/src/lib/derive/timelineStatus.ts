import type { RunExecutionStatus, StepExecutionStatus } from "@/types/enums";

export type VisualStatus = "pass" | "fail" | "running" | "pending" | "recovery" | "paused" | "error";

/** Step status → visual. COMPLETED and PASSED both mean "pass". */
export function stepVisualStatus(status: StepExecutionStatus): VisualStatus {
  switch (status) {
    case "COMPLETED":
    case "PASSED":
      return "pass";
    case "FAILED":
      return "fail";
    case "RUNNING":
      return "running";
    default:
      return "pending";
  }
}

export function runVisualStatus(status: RunExecutionStatus): VisualStatus {
  if (status === "PAUSED") return "paused";
  switch (status) {
    case "COMPLETED":
      return "pass";
    case "FAILED":
      return "fail";
    case "ERROR":
      return "error";
    case "RUNNING":
      return "running";
    default:
      return "pending";
  }
}
