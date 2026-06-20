// In-memory lifecycle for human-review decisions made in mock mode.
// Mirrors the live backend honestly: after a decision the run RESUMES (shows
// RUNNING for a few seconds — the backend only persists at the very end), then
// SETTLES to APPROVED with the decision attached. This lets the review banner
// demonstrate its "agent resuming…" state instead of vanishing instantly.
import type { ReviewDecisionBody } from "@/lib/api/endpoints";
import type { HumanReviewDecision, RunDetail, RunSummary } from "@/types/api";

interface MockDecision {
  decision: HumanReviewDecision;
  decidedAtMs: number;
}

const decisions = new Map<string, MockDecision>();
const RESUME_MS = 4_500;

export function submitMockDecision(runId: string, body: ReviewDecisionBody): void {
  decisions.set(runId, {
    decidedAtMs: Date.now(),
    decision: {
      review_action: body.action,
      reviewer_comments: body.comments ?? "",
      rerun_required: body.action === "RERUN_EXECUTION" || body.action === "REPLAN_AND_RERUN",
      rerun_scope: body.new_instruction ?? null,
      submitted_at: new Date().toISOString(),
    },
  });
}

type Phase = "none" | "resuming" | "settled";

function phaseOf(runId: string): Phase {
  const d = decisions.get(runId);
  if (!d) return "none";
  return Date.now() - d.decidedAtMs < RESUME_MS ? "resuming" : "settled";
}

export function applyReviewToSummary(summary: RunSummary): RunSummary {
  const phase = phaseOf(summary.run_id);
  if (phase === "none") return summary;
  // While resuming, the run is back in flight (RUNNING keeps the FE polling).
  if (phase === "resuming") return { ...summary, execution_status: "RUNNING" };
  return { ...summary, review_status: "APPROVED" };
}

export function applyReviewToDetail(detail: RunDetail): RunDetail {
  const phase = phaseOf(detail.summary.run_id);
  if (phase === "none") return detail;
  if (phase === "resuming") {
    return {
      ...detail,
      summary: { ...detail.summary, execution_status: "RUNNING" },
    };
  }
  const d = decisions.get(detail.summary.run_id)!;
  return {
    ...detail,
    summary: { ...detail.summary, review_status: "APPROVED" },
    review_decision: d.decision,
  };
}
