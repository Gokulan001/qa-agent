"use client";

import { motion } from "framer-motion";
import { AlertTriangle, CheckCircle2, type LucideIcon, RefreshCw, Search, Ticket, Zap } from "lucide-react";
import Link from "next/link";

import { QueryBoundary } from "@/components/feedback/QueryBoundary";
import { GlassCard } from "@/components/primitives/GlassCard";
import { RelativeTime } from "@/components/primitives/RelativeTime";
import { SectionHeader } from "@/components/primitives/SectionHeader";
import { Skeleton } from "@/components/ui/skeleton";
import { type ActivityEvent, type ActivityKind, buildActivityFeed } from "@/lib/derive/activityFeed";
import type { VisualStatus } from "@/lib/derive/timelineStatus";
import { listRow } from "@/motion/variants";
import { useRuns } from "@/lib/query/hooks";

const ICON: Record<ActivityKind, LucideIcon> = {
  running: Zap,
  recovery: RefreshCw,
  analysis: Search,
  jira: Ticket,
  complete: CheckCircle2,
  error: AlertTriangle,
};

const TONE: Record<VisualStatus, string> = {
  pass: "text-pass bg-pass/10",
  fail: "text-fail bg-fail/10",
  recovery: "text-recovery bg-recovery/10",
  running: "text-brand-400 bg-brand-500/10",
  pending: "text-charcoal-400 bg-white/5",
  paused: "text-violet-300 bg-violet-500/10",
  error: "text-amber-300 bg-amber-500/10",
};

function FeedRow({ event, index }: { event: ActivityEvent; index: number }) {
  const Icon = ICON[event.kind];
  return (
    <motion.li variants={listRow} custom={index} initial="hidden" animate="visible">
      <Link
        href={`/runs/${event.runId}`}
        className="flex items-start gap-3 rounded-lg px-2 py-2 transition-colors hover:bg-white/[0.03]"
      >
        <span className={`mt-0.5 flex size-7 shrink-0 items-center justify-center rounded-lg ${TONE[event.tone]}`}>
          <Icon className="size-3.5" />
        </span>
        <span className="min-w-0 flex-1">
          <span className="block text-sm leading-snug">{event.message}</span>
          <RelativeTime iso={event.at} className="text-charcoal-500 text-[11px]" />
        </span>
      </Link>
    </motion.li>
  );
}

export function AgentActivityFeed() {
  const runs = useRuns();

  return (
    <section className="space-y-3">
      <SectionHeader title="Agent activity" description="Recent orchestration events" />
      <GlassCard className="p-3">
        <QueryBoundary
          query={runs}
          skeleton={
            <div className="space-y-3 p-2">
              {Array.from({ length: 6 }).map((_, i) => (
                <div key={i} className="flex gap-3">
                  <Skeleton className="size-7 rounded-lg" />
                  <div className="flex-1 space-y-1.5">
                    <Skeleton className="h-3.5 w-4/5" />
                    <Skeleton className="h-2.5 w-16" />
                  </div>
                </div>
              ))}
            </div>
          }
        >
          {(list) => (
            <ul className="space-y-0.5">
              {buildActivityFeed(list).map((e, i) => (
                <FeedRow key={e.id} event={e} index={i} />
              ))}
            </ul>
          )}
        </QueryBoundary>
      </GlassCard>
    </section>
  );
}
