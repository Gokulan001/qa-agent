"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { api, fetchArtifactImage, type ReviewDecisionBody } from "@/lib/api/endpoints";
import type { ReplayStage } from "@/types/enums";

import { qk } from "./keys";

/** A screenshot as an image source. Fetched with the API key, so it cannot be a plain <img src> URL. */
export function useArtifactImage(runId: string, artifactId: string) {
  return useQuery({
    queryKey: qk.artifact(runId, artifactId),
    queryFn: () => fetchArtifactImage(runId, artifactId),
    staleTime: Infinity,
    retry: 1,
  });
}

export function useHealth() {
  return useQuery({
    queryKey: qk.health(),
    queryFn: api.health,
    refetchInterval: 20_000,
    retry: 1,
  });
}

export function useStats() {
  return useQuery({
    queryKey: qk.stats(),
    queryFn: api.getStats,
    staleTime: 15_000,
  });
}

export function useRuns() {
  return useQuery({
    queryKey: qk.runs(),
    queryFn: api.getRuns,
    refetchInterval: (query) =>
      query.state.data?.some((r) => r.execution_status === "RUNNING") ? 5_000 : false,
  });
}

export function useRunDetail(id: string) {
  return useQuery({
    queryKey: qk.runDetail(id),
    queryFn: () => api.getRunDetail(id),
    enabled: Boolean(id),
    refetchInterval: (query) => {
      const status = query.state.data?.summary.execution_status;
      return status === "RUNNING" || status === "PAUSED" ? 4_000 : false;
    },
  });
}

export function useEvidence(id: string) {
  return useQuery({
    queryKey: qk.evidence(id),
    queryFn: () => api.getEvidence(id),
    enabled: Boolean(id),
    staleTime: 60_000,
  });
}

export function useReport(id: string) {
  return useQuery({
    queryKey: qk.report(id),
    queryFn: () => api.getReport(id),
    enabled: Boolean(id),
    staleTime: 60_000,
  });
}

export function useStartRun() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ instruction, demoScenario }: { instruction: string; demoScenario?: string }) =>
      api.startRun(instruction, demoScenario),
    retry: 0,
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: qk.runs() });
      qc.invalidateQueries({ queryKey: qk.stats() });
    },
  });
}

export function useResumeRun(runId: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: () => api.resumeRun(runId),
    retry: 0,
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: qk.run(runId) });
      qc.invalidateQueries({ queryKey: qk.runs() });
      qc.invalidateQueries({ queryKey: qk.stats() });
    },
  });
}

export function useCreateJiraTicket(runId: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: () => api.createJiraTicket(runId),
    retry: 0,
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: qk.run(runId) });
      qc.invalidateQueries({ queryKey: qk.runs() });
      qc.invalidateQueries({ queryKey: qk.stats() });
    },
  });
}

export function useReplayRun(runId: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (fromStage: ReplayStage) => api.replayRun(runId, fromStage),
    retry: 0,
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: qk.runs() });
      qc.invalidateQueries({ queryKey: qk.stats() });
    },
  });
}

export function useSubmitDecision(runId: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (body: ReviewDecisionBody) => api.submitDecision(runId, body),
    retry: 0,
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: qk.run(runId) });
      qc.invalidateQueries({ queryKey: qk.runs() });
      qc.invalidateQueries({ queryKey: qk.stats() });
    },
  });
}
