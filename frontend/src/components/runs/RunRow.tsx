"use client";

import { ChevronRight, RefreshCw } from "lucide-react";
import Link from "next/link";

import { DurationPill } from "@/components/primitives/DurationPill";
import { GlassCard } from "@/components/primitives/GlassCard";
import { RelativeTime } from "@/components/primitives/RelativeTime";
import { SeverityBadge } from "@/components/primitives/SeverityBadge";
import { RunStatusPill } from "@/components/primitives/StatusPill";
import { cn } from "@/lib/utils";
import type { RunSummary } from "@/types/api";

export function RunRow({ run }: { run: RunSummary }) {
  const needsReview = run.review_status === "PENDING";
  return (
    <Link href={`/runs/${run.run_id}`} className="block">
      <GlassCard
        interactive
        className={cn(
          "flex items-center gap-3 p-3.5",
          needsReview && "border-l-2 border-l-violet-500/70 ring-1 ring-inset ring-violet-500/20",
        )}
      >
        <RunStatusPill status={run.execution_status} />
        <div className="min-w-0 flex-1">
          <div className="truncate text-sm font-medium">{run.test_name}</div>
          <div className="text-charcoal-500 truncate font-mono text-[11px]">{run.run_id}</div>
        </div>
        {needsReview ? (
          <span className="rounded-full bg-violet-500/12 px-2 py-0.5 text-[10px] font-medium uppercase tracking-wide text-violet-300 ring-1 ring-inset ring-violet-500/30">
            Review
          </span>
        ) : null}
        {run.recovered ? (
          <span className="text-recovery inline-flex items-center gap-1 text-xs tabular-nums">
            <RefreshCw className="size-3" />
            {run.recovery_count}
          </span>
        ) : null}
        <SeverityBadge severity={run.severity} />
        <DurationPill ms={run.duration_ms} className="hidden sm:inline" />
        <RelativeTime
          iso={run.started_at}
          className="text-charcoal-500 hidden w-24 text-right text-xs md:block"
        />
        <ChevronRight className="text-charcoal-600 size-4 shrink-0" />
      </GlassCard>
    </Link>
  );
}
