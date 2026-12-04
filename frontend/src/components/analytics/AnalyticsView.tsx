"use client";

import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

import { QueryBoundary } from "@/components/feedback/QueryBoundary";
import { GlassCard } from "@/components/primitives/GlassCard";
import { EmptyState } from "@/components/primitives/EmptyState";
import { Skeleton } from "@/components/ui/skeleton";
import {
  durationDistribution,
  outcomeBreakdown,
  passRateTrend,
  severityBreakdown,
} from "@/lib/derive/analytics";
import { useRuns } from "@/lib/query/hooks";
import { BarChart3 } from "lucide-react";

const OUTCOME_COLOR: Record<string, string> = {
  Passed: "var(--status-pass)",
  Recovered: "var(--status-recovery)",
  Failed: "var(--status-fail)",
  "Agent error": "oklch(0.828 0.189 84.429)",
  Running: "var(--brand-500)",
};

const SEV_COLOR: Record<string, string> = {
  LOW: "var(--sev-low)",
  MEDIUM: "var(--sev-med)",
  HIGH: "var(--sev-high)",
  CRITICAL: "var(--sev-crit)",
};

const tooltipStyle = {
  background: "var(--charcoal-850)",
  border: "1px solid rgba(255,255,255,0.1)",
  borderRadius: 8,
  fontSize: 12,
} as const;

const axisTick = { fill: "var(--charcoal-500)", fontSize: 11 } as const;

function ChartCard({ title, children }: { title: string; children: React.ReactElement }) {
  return (
    <GlassCard className="p-5">
      <div className="text-charcoal-400 mb-4 text-xs font-medium uppercase tracking-wider">{title}</div>
      <div className="h-60">
        <ResponsiveContainer width="100%" height="100%">
          {children}
        </ResponsiveContainer>
      </div>
    </GlassCard>
  );
}

function ChartGridSkeleton() {
  return (
    <div className="grid gap-4 lg:grid-cols-2">
      {Array.from({ length: 4 }).map((_, i) => (
        <Skeleton key={i} className="h-80 rounded-2xl" />
      ))}
    </div>
  );
}

export function AnalyticsView() {
  const runs = useRuns();

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight">Analytics</h1>
        <p className="text-charcoal-400 mt-1 text-sm">Trends across all QA runs.</p>
      </div>

      <QueryBoundary query={runs} skeleton={<ChartGridSkeleton />}>
        {(list) => {
          if (list.length === 0) {
            return <EmptyState icon={BarChart3} title="No data yet" description="Run some tests to see analytics." />;
          }
          const trend = passRateTrend(list);
          const outcome = outcomeBreakdown(list);
          const duration = durationDistribution(list);
          const severity = severityBreakdown(list);

          return (
            <div className="grid gap-4 lg:grid-cols-2">
              <ChartCard title="Pass rate over time">
                <AreaChart data={trend} margin={{ top: 8, right: 8, bottom: 0, left: -16 }}>
                  <defs>
                    <linearGradient id="passGrad" x1="0" y1="0" x2="0" y2="1">
                      <stop offset="0%" stopColor="var(--brand-500)" stopOpacity={0.5} />
                      <stop offset="100%" stopColor="var(--brand-500)" stopOpacity={0} />
                    </linearGradient>
                  </defs>
                  <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.05)" />
                  <XAxis dataKey="label" tick={axisTick} tickLine={false} axisLine={false} />
                  <YAxis domain={[0, 100]} tick={axisTick} tickLine={false} axisLine={false} unit="%" />
                  <Tooltip contentStyle={tooltipStyle} cursor={{ stroke: "rgba(255,255,255,0.1)" }} />
                  <Area
                    type="monotone"
                    dataKey="passRate"
                    stroke="var(--brand-400)"
                    strokeWidth={2}
                    fill="url(#passGrad)"
                  />
                </AreaChart>
              </ChartCard>

              <ChartCard title="Outcome breakdown">
                <PieChart>
                  <Pie
                    data={outcome}
                    dataKey="value"
                    nameKey="name"
                    innerRadius={55}
                    outerRadius={85}
                    paddingAngle={3}
                    stroke="none"
                  >
                    {outcome.map((d) => (
                      <Cell key={d.name} fill={OUTCOME_COLOR[d.name] ?? "var(--charcoal-600)"} />
                    ))}
                  </Pie>
                  <Tooltip contentStyle={tooltipStyle} />
                </PieChart>
              </ChartCard>

              <ChartCard title="Execution duration">
                <BarChart data={duration} margin={{ top: 8, right: 8, bottom: 0, left: -16 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.05)" vertical={false} />
                  <XAxis dataKey="label" tick={axisTick} tickLine={false} axisLine={false} />
                  <YAxis allowDecimals={false} tick={axisTick} tickLine={false} axisLine={false} />
                  <Tooltip contentStyle={tooltipStyle} cursor={{ fill: "rgba(255,255,255,0.04)" }} />
                  <Bar dataKey="count" fill="var(--brand-500)" radius={[4, 4, 0, 0]} />
                </BarChart>
              </ChartCard>

              {severity.length > 0 ? (
                <ChartCard title="Failures by severity">
                  <BarChart data={severity} margin={{ top: 8, right: 8, bottom: 0, left: -16 }}>
                    <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.05)" vertical={false} />
                    <XAxis dataKey="name" tick={axisTick} tickLine={false} axisLine={false} />
                    <YAxis allowDecimals={false} tick={axisTick} tickLine={false} axisLine={false} />
                    <Tooltip contentStyle={tooltipStyle} cursor={{ fill: "rgba(255,255,255,0.04)" }} />
                    <Bar dataKey="value" radius={[4, 4, 0, 0]}>
                      {severity.map((d) => (
                        <Cell key={d.name} fill={SEV_COLOR[d.name] ?? "var(--charcoal-600)"} />
                      ))}
                    </Bar>
                  </BarChart>
                </ChartCard>
              ) : (
                <GlassCard className="p-5">
                  <div className="text-charcoal-400 mb-4 text-xs font-medium uppercase tracking-wider">
                    Failures by severity
                  </div>
                  <div className="text-charcoal-500 flex h-60 items-center justify-center text-xs">
                    No failures recorded.
                  </div>
                </GlassCard>
              )}
            </div>
          );
        }}
      </QueryBoundary>
    </div>
  );
}
