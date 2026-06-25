import { getUseMocks } from "@/config/dataSource";
import { env } from "@/config/env";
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
import type { HumanReviewAction } from "@/types/enums";

import { request } from "./client";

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
};

/** Binary artifact URL for <img src>. Mock-aware. */
export function artifactUrl(runId: string, artifactId: string): string {
  if (getUseMocks()) return mockArtifactUrl(runId, artifactId);
  return `${env.apiBaseUrl}/runs/${runId}/artifacts/${artifactId}`;
}
