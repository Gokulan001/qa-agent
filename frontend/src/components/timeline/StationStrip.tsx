"use client";

import { motion } from "framer-motion";
import { ChevronRight } from "lucide-react";
import { useRouter } from "next/navigation";

import type { VisualStatus } from "@/lib/derive/timelineStatus";
import { cn } from "@/lib/utils";

import type { JourneyStage } from "./buildTimeline";
import { STAGE_META } from "./stationConfig";

const STATUS_RING: Record<VisualStatus, string> = {
  pass: "text-pass ring-pass/30 bg-pass/10",
  fail: "text-fail ring-fail/30 bg-fail/10",
  recovery: "text-recovery ring-recovery/30 bg-recovery/10",
  running: "text-brand-400 ring-brand-500/40 bg-brand-500/10",
  pending: "text-charcoal-500 ring-white/10 bg-white/5",
  paused: "text-violet-300 ring-violet-500/40 bg-violet-500/10",
  error: "text-amber-300 ring-amber-500/40 bg-amber-500/10",
};

export function StationStrip({
  stages,
  runId,
  className,
}: {
  stages: JourneyStage[];
  runId?: string;
  className?: string;
}) {
  const router = useRouter();
  const go = (kind: string) => {
    if (runId) router.push(`/runs/${runId}#${kind}`);
  };

  return (
    <div className={cn("flex items-center gap-1 overflow-x-auto pb-1", className)}>
      {stages.map((stage, i) => {
        const Meta = STAGE_META[stage.kind];
        return (
          <div key={`${stage.kind}-${i}`} className="flex items-center gap-1">
            <motion.button
              type="button"
              onClick={() => go(stage.kind)}
              initial={{ opacity: 0, y: 8 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ delay: 0.1 + i * 0.07, duration: 0.3 }}
              className={cn(
                "flex min-w-[8.5rem] flex-col gap-2.5 rounded-xl border border-white/5 bg-white/[0.02] p-3 text-left transition-colors",
                runId && "cursor-pointer hover:border-white/15 hover:bg-white/[0.04]",
              )}
            >
              <div className="flex items-center justify-between">
                <span
                  className={cn(
                    "flex size-7 items-center justify-center rounded-lg ring-1 ring-inset",
                    STATUS_RING[stage.status],
                  )}
                >
                  <Meta.icon className="size-3.5" />
                </span>
                {stage.status === "running" ? (
                  <span className="bg-brand-400 size-1.5 animate-pulse rounded-full" />
                ) : null}
              </div>
              <div className="min-w-0">
                <div className="text-xs font-medium">{stage.label}</div>
                {stage.detail ? (
                  <div className="text-charcoal-500 truncate text-[10px]">{stage.detail}</div>
                ) : null}
              </div>
            </motion.button>
            {i < stages.length - 1 ? (
              <ChevronRight className="text-charcoal-600 size-3.5 shrink-0" />
            ) : null}
          </div>
        );
      })}
    </div>
  );
}
