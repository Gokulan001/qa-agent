import type { DashboardStats } from "@/types/api";

/** Pass rate over decided runs (passed / (passed + failed)). */
export function passRate(stats: DashboardStats): number {
  const decided = stats.passed + stats.failed;
  return decided === 0 ? 0 : (stats.passed / decided) * 100;
}

/** Recovery success rate (recovered / (recovered + failed)) — how often self-healing saved a run. */
export function recoverySuccessRate(stats: DashboardStats): number {
  const attempted = stats.recovered + stats.failed;
  return attempted === 0 ? 0 : (stats.recovered / attempted) * 100;
}
