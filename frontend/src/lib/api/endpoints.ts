import { getUseMocks } from "@/config/dataSource";
import { mockArtifactUrl } from "@/lib/mocks";
import type {
  DashboardStats,
  EvidenceView,
  HealthResponse,
  RunDetail,
  RunSummary,
  StartRunResponse,
  StructuredQAReport,
} from "@/types/api";
import type { HumanReviewAction, ReplayStage } from "@/types/enums";

import { apiFetch, request } from "./client";

/** Body for POST /runs/{id}/decision — mirrors the backend ReviewDecision model. */
export interface ReviewDecisionBody {
  action: HumanReviewAction;
  comments?: string | null;
  new_instruction?: string | null;
}

export const api = {
  health: () => request<HealthResponse>("/health"),
  startRun: (userInstruction: string, demoScenario?: string) =>
    request<StartRunResponse>("/run", {
      method: "POST",
      body: JSON.stringify({ user_instruction: userInstruction, demo_scenario: demoScenario ?? null }),
    }),
  getRuns: () => request<RunSummary[]>("/runs"),
  getStats: () => request<DashboardStats>("/stats"),
  getRunDetail: (id: string) => request<RunDetail>(`/runs/${id}`),
  getEvidence: (id: string) => request<EvidenceView>(`/runs/${id}/evidence`),
  getReport: (id: string) => request<StructuredQAReport>(`/runs/${id}/report`),
  submitDecision: (id: string, body: ReviewDecisionBody) =>
    request<{ ok: boolean }>(`/runs/${id}/decision`, {
      method: "POST",
      body: JSON.stringify(body),
    }),
  /** Retry an Agent-error run from the step that stopped. */
  resumeRun: (id: string) => request<{ ok: boolean }>(`/runs/${id}/resume`, { method: "POST" }),
  /** Try again to create the Jira ticket of a run whose first attempt failed. */
  createJiraTicket: (id: string) =>
    request<{ jira_issue_key: string | null; jira_error: string | null }>(`/runs/${id}/jira`, { method: "POST" }),
  /** Start a new run from a saved stage of this run. */
  replayRun: (id: string, fromStage: ReplayStage) =>
    request<StartRunResponse>(`/runs/${id}/replay`, {
      method: "POST",
      body: JSON.stringify({ from_stage: fromStage }),
    }),
};

/** The screenshot as a data URL, ready for <img src>. A plain image URL cannot carry the API key header,
 *  so the image is fetched here with it, which also keeps the key out of the URL. */
export async function fetchArtifactImage(runId: string, artifactId: string): Promise<string> {
  if (getUseMocks()) return mockArtifactUrl(runId, artifactId);
  const blob = await (await apiFetch(`/runs/${runId}/artifacts/${artifactId}`)).blob();
  return new Promise<string>((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve(reader.result as string);
    reader.onerror = () => reject(reader.error);
    reader.readAsDataURL(blob);
  });
}
