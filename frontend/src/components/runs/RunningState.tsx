"use client";

import { AnimatePresence, motion } from "framer-motion";
import { Loader2 } from "lucide-react";

import { GlassCard } from "@/components/primitives/GlassCard";
import type { RunDetail } from "@/types/api";

/**
 * Shown on the Run Detail page while a run is in flight. The backend only
 * persists the full result at the end, so mid-run there is little to render —
 * this gives the reviewer a clear "working…" state instead of an empty body.
 */
export function RunningState({ detail }: { detail: RunDetail }) {
  const show = detail.summary.execution_status === "RUNNING";
  const plannedSteps = detail.execution_plan?.planned_steps.length ?? 0;
  const doneSteps = detail.step_results.length;

  return (
    <AnimatePresence initial={false}>
      {show ? (
        <motion.div
          key="running-state"
          initial={{ opacity: 0, height: 0, y: -8 }}
          animate={{ opacity: 1, height: "auto", y: 0 }}
          exit={{ opacity: 0, height: 0, y: -8 }}
          transition={{ duration: 0.35, ease: "easeOut" }}
          className="overflow-hidden"
        >
          <GlassCard
            strong
            className="ring-brand-500/25 relative overflow-hidden p-8 text-center ring-1 ring-inset"
          >
            <div className="from-brand-500/60 to-violet-500/50 absolute inset-x-0 top-0 h-px bg-gradient-to-r" />

            <div className="flex flex-col items-center gap-4">
              <span className="text-brand-400 ring-brand-500/30 bg-brand-500/10 relative flex size-12 items-center justify-center rounded-2xl ring-1 ring-inset">
                <span className="bg-brand-500/20 absolute inset-0 animate-ping rounded-2xl" />
                <Loader2 className="size-6 animate-spin" />
              </span>

              <div>
                <div className="text-base font-semibold">Agent is running your test</div>
                <p className="text-charcoal-400 mx-auto mt-1.5 max-w-md text-sm leading-relaxed">
                  {detail.summary.user_instruction}
                </p>
              </div>

              <div className="text-charcoal-500 flex items-center gap-2 text-xs">
                <span className="bg-brand-400 size-1.5 animate-pulse rounded-full" />
                Live — this page updates automatically as the agent works.
              </div>

              {plannedSteps > 0 ? (
                <div className="text-charcoal-500 mt-1 text-[11px] tabular-nums">
                  {doneSteps} / {plannedSteps} steps executed
                </div>
              ) : null}
            </div>
          </GlassCard>
        </motion.div>
      ) : null}
    </AnimatePresence>
  );
}
