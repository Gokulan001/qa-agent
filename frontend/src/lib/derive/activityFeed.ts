import type { VisualStatus } from "@/lib/derive/timelineStatus";
import type { RunSummary } from "@/types/api";

export type ActivityKind = "running" | "recovery" | "analysis" | "jira" | "complete" | "error";

export interface ActivityEvent {
  id: string;
  runId: string;
  kind: ActivityKind;
  message: string;
  at: string;
  tone: VisualStatus;
}

/** Derives an "agent activity" feed from recent run outcomes (not real-time). */
export function buildActivityFeed(runs: RunSummary[], limit = 12): ActivityEvent[] {
  const events: ActivityEvent[] = [];

  for (const r of runs) {
    const at = r.completed_at ?? r.started_at;

    if (r.execution_status === "RUNNING") {
      events.push({
        id: `${r.run_id}-running`,
        runId: r.run_id,
        kind: "running",
        message: `Executing "${r.test_name}"`,
        at: r.started_at,
        tone: "running",
      });
      continue;
    }

    if (r.execution_status === "ERROR") {
      events.push({
        id: `${r.run_id}-error`,
        runId: r.run_id,
        kind: "error",
        message: `Agent error on "${r.test_name}" (no verdict)`,
        at,
        tone: "error",
      });
      continue;
    }

    if (r.recovered) {
      events.push({
        id: `${r.run_id}-recovery`,
        runId: r.run_id,
        kind: "recovery",
        message: `Recovery succeeded on "${r.test_name}" (${r.recovery_count} attempts)`,
        at,
        tone: "recovery",
      });
    }

    if (r.execution_status === "FAILED") {
      events.push({
        id: `${r.run_id}-analysis`,
        runId: r.run_id,
        kind: "analysis",
        message: `Failure analyzed: "${r.test_name}"${r.severity ? ` · ${r.severity}` : ""}`,
        at,
        tone: "fail",
      });
      if (r.jira_issue_key) {
        events.push({
          id: `${r.run_id}-jira`,
          runId: r.run_id,
          kind: "jira",
          message: `Jira ${r.jira_issue_key} created for "${r.test_name}"`,
          at,
          tone: "fail",
        });
      }
    } else {
      events.push({
        id: `${r.run_id}-complete`,
        runId: r.run_id,
        kind: "complete",
        message: `"${r.test_name}" passed`,
        at,
        tone: "pass",
      });
    }
  }

  return events
    .sort((a, b) => new Date(b.at).getTime() - new Date(a.at).getTime())
    .slice(0, limit);
}
