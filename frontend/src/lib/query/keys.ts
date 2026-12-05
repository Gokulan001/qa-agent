export const qk = {
  all: ["qa"] as const,
  health: () => [...qk.all, "health"] as const,
  stats: () => [...qk.all, "stats"] as const,
  runs: () => [...qk.all, "runs"] as const,
  run: (id: string) => [...qk.all, "run", id] as const,
  runDetail: (id: string) => [...qk.run(id), "detail"] as const,
  evidence: (id: string) => [...qk.run(id), "evidence"] as const,
  report: (id: string) => [...qk.run(id), "report"] as const,
  artifact: (runId: string, artifactId: string) => [...qk.run(runId), "artifact", artifactId] as const,
};
