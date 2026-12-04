import { ApiError } from "@/lib/api/ApiError";
import type { DashboardStats, RunSummary } from "@/types/api";

import { deriveStats, getRunDetail, RUN_SUMMARIES } from "./fixtures";
import { MOCK_CONFIG, mockDelay } from "./latency";
import { applyReviewToDetail, applyReviewToSummary, submitMockDecision } from "./reviewStore";
import { createSessionRun, findSessionRun, getSessionDetail, getSessionSummaries } from "./runtime";

export { mockArtifactUrl } from "./artifacts";

const EMPTY_EVIDENCE = {
  screenshots: [],
  console_logs: [],
  network_logs: [],
  trace: null,
  video: null,
};

function allSummaries(): RunSummary[] {
  return [...getSessionSummaries(), ...RUN_SUMMARIES].map(applyReviewToSummary);
}

function combinedStats(): DashboardStats {
  const session = getSessionSummaries();
  if (session.length === 0) return deriveStats();
  const all = allSummaries();
  return {
    total_runs: all.length,
    passed: all.filter((r) => r.execution_status === "COMPLETED").length,
    failed: all.filter((r) => r.execution_status === "FAILED").length,
    errored: all.filter((r) => r.execution_status === "ERROR").length,
    recovered: all.filter((r) => r.recovered).length,
    pending_reviews: all.filter((r) => r.review_status === "PENDING").length,
    jira_tickets: all.filter((r) => r.jira_issue_key != null).length,
  };
}

function parseInstruction(init?: RequestInit): string {
  try {
    const body = typeof init?.body === "string" ? init.body : "{}";
    return JSON.parse(body).user_instruction ?? "New run";
  } catch {
    return "New run";
  }
}

/** Routes a request path to a fixture or a live-feeling session run. */
export async function mockRequest<T>(path: string, init?: RequestInit): Promise<T> {
  await mockDelay();
  if (MOCK_CONFIG.forceError) {
    throw new ApiError(500, "SERVER", "Forced mock error (toggle in latency.ts).", path);
  }

  const method = (init?.method ?? "GET").toUpperCase();
  const clean = path.split("?")[0];

  if (clean === "/health") return { status: "ok" } as T;
  if (clean === "/run" && method === "POST") {
    return { run_id: createSessionRun(parseInstruction(init)) } as T;
  }

  const decision = clean.match(/^\/runs\/([^/]+)\/decision$/);
  if (decision && method === "POST") {
    const body = typeof init?.body === "string" ? JSON.parse(init.body) : {};
    submitMockDecision(decision[1], body);
    return { ok: true } as T;
  }
  if (clean === "/runs") return allSummaries() as T;
  if (clean === "/stats") return combinedStats() as T;

  const detail = clean.match(/^\/runs\/([^/]+)$/);
  if (detail) {
    const session = findSessionRun(detail[1]);
    if (session) return getSessionDetail(session) as T;
    const d = getRunDetail(detail[1]);
    if (!d) throw new ApiError(404, "NOT_FOUND", "Run not found.", path);
    return applyReviewToDetail(d) as T;
  }

  const evidence = clean.match(/^\/runs\/([^/]+)\/evidence$/);
  if (evidence) {
    if (findSessionRun(evidence[1])) return EMPTY_EVIDENCE as T;
    const d = getRunDetail(evidence[1]);
    if (!d) throw new ApiError(404, "NOT_FOUND", "Run not found.", path);
    return (d.evidence ?? EMPTY_EVIDENCE) as T;
  }

  const report = clean.match(/^\/runs\/([^/]+)\/report$/);
  if (report) {
    const d = getRunDetail(report[1]);
    if (!d?.qa_report) throw new ApiError(404, "NOT_FOUND", "Report not found.", path);
    return d.qa_report as T;
  }

  throw new ApiError(404, "NOT_FOUND", `No mock handler for ${path}`, path);
}
