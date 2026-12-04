"use client";

import { motion } from "framer-motion";

import type { VisualStatus } from "@/lib/derive/timelineStatus";
import { cn } from "@/lib/utils";
import type { RunDetail } from "@/types/api";

import { buildJourney } from "./buildTimeline";
import type { StageKind } from "./stationConfig";
import { STAGE_META } from "./stationConfig";

const NODE: Record<VisualStatus, string> = {
  pass: "border-pass/40 bg-pass/10 text-pass",
  fail: "border-fail/40 bg-fail/10 text-fail",
  recovery: "border-recovery/40 bg-recovery/10 text-recovery",
  running: "border-brand-500/50 bg-brand-500/10 text-brand-400",
  pending: "border-white/10 bg-white/5 text-charcoal-500",
  paused: "border-violet-500/50 bg-violet-500/10 text-violet-300",
  error: "border-amber-500/50 bg-amber-500/10 text-amber-300",
};

export function GraphView({
  detail,
  onFocus,
}: {
  detail: RunDetail;
  onFocus?: (kind: StageKind) => void;
}) {
  const stages = buildJourney(detail);

  return (
    <div className="glass overflow-x-auto rounded-2xl p-8">
      <div className="flex min-w-max items-start justify-center">
        {stages.map((s, i) => {
          const Meta = STAGE_META[s.kind];
          return (
            <div key={`${s.kind}-${i}`} className="flex items-center">
              <motion.button
                type="button"
                onClick={() => onFocus?.(s.kind)}
                initial={{ opacity: 0, scale: 0.9 }}
                animate={{ opacity: 1, scale: 1 }}
                transition={{ delay: i * 0.08, duration: 0.3 }}
                className="flex w-32 flex-col items-center gap-3 rounded-xl p-3 transition-colors hover:bg-white/[0.03]"
              >
                <span
                  className={cn(
                    "flex size-12 items-center justify-center rounded-xl border",
                    NODE[s.status],
                    s.status === "running" && "animate-pulse",
                  )}
                >
                  <Meta.icon className="size-5" />
                </span>
                <div className="text-center">
                  <div className="text-xs font-medium">{s.label}</div>
                  {s.detail ? <div className="text-charcoal-500 text-[10px]">{s.detail}</div> : null}
                </div>
              </motion.button>
              {i < stages.length - 1 ? (
                <motion.div
                  initial={{ scaleX: 0 }}
                  animate={{ scaleX: 1 }}
                  transition={{ delay: i * 0.08 + 0.12, duration: 0.3 }}
                  className="mt-6 h-px w-8 origin-left bg-gradient-to-r from-white/25 to-white/5"
                />
              ) : null}
            </div>
          );
        })}
      </div>
    </div>
  );
}
