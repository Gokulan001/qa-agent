"use client";

import { ArrowUpRight } from "lucide-react";
import Link from "next/link";

import { GlassCard } from "@/components/primitives/GlassCard";
import { SeverityBadge } from "@/components/primitives/SeverityBadge";
import { RunStatusPill } from "@/components/primitives/StatusPill";
import { buildJourney } from "@/components/timeline/buildTimeline";
import { StationStrip } from "@/components/timeline/StationStrip";
import { Skeleton } from "@/components/ui/skeleton";
import { useRunDetail, useRuns } from "@/lib/query/hooks";

export function MissionControl() {
  const runs = useRuns();
  const latest = runs.data?.[0];
  const detail = useRunDetail(latest?.run_id ?? "");
  const d = detail.data;

  return (
    <GlassCard className="relative overflow-hidden p-6">
      <div className="bg-grid pointer-events-none absolute inset-0 opacity-30" />
      <div className="from-brand-500/15 pointer-events-none absolute -right-24 -top-28 size-72 rounded-full bg-gradient-to-br to-transparent blur-3xl" />

      <div className="relative">
        <div className="flex items-center justify-between">
          <span className="text-charcoal-400 font-mono text-[11px] uppercase tracking-[0.18em]">
            Latest run · Mission Control
          </span>
          {latest ? <RunStatusPill status={latest.execution_status} /> : null}
        </div>

        {!latest ? (
          <div className="mt-4">
            <Skeleton className="h-7 w-72" />
            <Skeleton className="mt-5 h-24 w-full" />
          </div>
        ) : (
          <>
            <div className="mt-3 flex flex-wrap items-center gap-3">
              <h2 className="text-xl font-semibold tracking-tight">{latest.test_name}</h2>
              <SeverityBadge severity={latest.severity} />
            </div>
            <p className="text-charcoal-500 mt-1 font-mono text-xs">{latest.run_id}</p>

            <div className="mt-5">
              {d ? (
                <StationStrip stages={buildJourney(d)} runId={latest.run_id} />
              ) : (
                <Skeleton className="h-24 w-full" />
              )}
            </div>

            <div className="mt-5">
              <Link
                href={`/runs/${latest.run_id}`}
                className="text-brand-400 inline-flex items-center gap-1 text-sm transition-colors hover:text-brand-400/80"
              >
                Open run detail
                <ArrowUpRight className="size-3.5" />
              </Link>
            </div>
          </>
        )}
      </div>
    </GlassCard>
  );
}
