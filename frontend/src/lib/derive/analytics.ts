import type { RunSummary } from "@/types/api";
import type { SeverityLevel } from "@/types/enums";

export interface TrendPoint {
  label: string;
  passRate: number;
  runs: number;
}

/** Pass rate bucketed by hour (mock runs span one day, so hourly reads best). */
export function passRateTrend(runs: RunSummary[]): TrendPoint[] {
  const byHour = new Map<string, { passed: number; decided: number; total: number }>();
  for (const r of runs) {
    const key = r.started_at.slice(0, 13); // YYYY-MM-DDTHH
    const e = byHour.get(key) ?? { passed: 0, decided: 0, total: 0 };
    e.total += 1;
    if (r.execution_status === "COMPLETED") {
      e.passed += 1;
      e.decided += 1;
    } else if (r.execution_status === "FAILED") {
      e.decided += 1;
    }
    byHour.set(key, e);
  }
  return [...byHour.entries()]
    .sort(([a], [b]) => a.localeCompare(b))
    .map(([key, e]) => ({
      label: `${key.slice(11, 13)}:00`,
      passRate: e.decided === 0 ? 0 : Math.round((e.passed / e.decided) * 100),
      runs: e.total,
    }));
}

export interface NamedCount {
  name: string;
  value: number;
}

export function outcomeBreakdown(runs: RunSummary[]): NamedCount[] {
  const passed = runs.filter((r) => r.execution_status === "COMPLETED" && !r.recovered).length;
  const recovered = runs.filter((r) => r.recovered).length;
  const failed = runs.filter((r) => r.execution_status === "FAILED").length;
  const errored = runs.filter((r) => r.execution_status === "ERROR").length;
  const running = runs.filter((r) => r.execution_status === "RUNNING").length;
  return [
    { name: "Passed", value: passed },
    { name: "Recovered", value: recovered },
    { name: "Failed", value: failed },
    { name: "Agent error", value: errored },
    { name: "Running", value: running },
  ].filter((d) => d.value > 0);
}

export interface DurationBucket {
  label: string;
  count: number;
}

export function durationDistribution(runs: RunSummary[]): DurationBucket[] {
  const buckets = [
    { label: "<5s", max: 5_000 },
    { label: "5–10s", max: 10_000 },
    { label: "10–20s", max: 20_000 },
    { label: "20s+", max: Infinity },
  ];
  const out = buckets.map((b) => ({ label: b.label, count: 0 }));
  for (const r of runs) {
    if (r.duration_ms == null) continue;
    const i = buckets.findIndex((b) => (r.duration_ms as number) < b.max);
    if (i >= 0) out[i].count += 1;
  }
  return out;
}

export function severityBreakdown(runs: RunSummary[]): NamedCount[] {
  const order: SeverityLevel[] = ["LOW", "MEDIUM", "HIGH", "CRITICAL"];
  return order
    .map((s) => ({ name: s, value: runs.filter((r) => r.severity === s).length }))
    .filter((d) => d.value > 0);
}
