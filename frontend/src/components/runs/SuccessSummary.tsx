"use client";

import { AnimatePresence, motion } from "framer-motion";
import { CheckCircle2, ShieldCheck } from "lucide-react";

import { DurationPill } from "@/components/primitives/DurationPill";
import { GlassCard } from "@/components/primitives/GlassCard";
import { buildJourney } from "@/components/timeline/buildTimeline";
import { StationStrip } from "@/components/timeline/StationStrip";
import { cn } from "@/lib/utils";
import type { RunDetail } from "@/types/api";

function Fact({ label, value }: { label: string; value: React.ReactNode }) {
  return (
    <div>
      <div className="text-charcoal-500 text-[10px] font-medium uppercase tracking-wider">{label}</div>
      <div className="text-charcoal-200 mt-0.5 text-sm tabular-nums">{value}</div>
    </div>
  );
}

function Body({ detail }: { detail: RunDetail }) {
  const s = detail.summary;
  const steps = detail.step_results;
  const assertionsPassed = steps.reduce((n, st) => n + st.passed_assertion_keys.length, 0);
  const recovered = s.recovery_count > 0;

  return (
    <GlassCard
      strong
      className={cn(
        "relative overflow-hidden p-5 ring-1 ring-inset",
        recovered ? "ring-recovery/25" : "ring-pass/25",
      )}
    >
      <div
        className={cn(
          "absolute inset-x-0 top-0 h-px bg-gradient-to-r",
          recovered ? "from-recovery/60 to-pass/60" : "from-pass/60 to-emerald-400/40",
        )}
      />
      <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-2.5">
          <span
            className={cn(
              "flex size-8 items-center justify-center rounded-lg ring-1 ring-inset",
              recovered
                ? "text-recovery ring-recovery/30 bg-recovery/10"
                : "text-pass ring-pass/30 bg-pass/10",
            )}
          >
            {recovered ? <ShieldCheck className="size-4" /> : <CheckCircle2 className="size-4" />}
          </span>
          <div>
            <div className="text-sm font-semibold">
              {recovered
                ? `Passed — self-healed ${s.recovery_count} time${s.recovery_count > 1 ? "s" : ""}`
                : "All checks passed"}
            </div>
            <div className="text-charcoal-500 text-xs">
              {recovered
                ? "The agent hit a snag, recovered on its own, and finished green."
                : "Every planned step ran and every assertion held."}
            </div>
          </div>
        </div>
        <DurationPill ms={s.duration_ms} />
      </div>

      <div className="mb-4 grid grid-cols-3 gap-4">
        <Fact label="Steps executed" value={steps.length} />
        <Fact label="Assertions passed" value={assertionsPassed} />
        <Fact label="Self-heals" value={s.recovery_count} />
      </div>

      <StationStrip stages={buildJourney(detail)} />
    </GlassCard>
  );
}

/** Affirmative counterpart to ReviewBanner — celebrates a clean (or self-healed) pass. */
export function SuccessSummary({ detail }: { detail: RunDetail }) {
  const s = detail.summary;
  const show = s.execution_status === "COMPLETED" && !detail.failure_analysis;

  return (
    <AnimatePresence initial={false}>
      {show ? (
        <motion.div
          key="success-summary"
          initial={{ opacity: 0, height: 0, y: -8 }}
          animate={{ opacity: 1, height: "auto", y: 0 }}
          exit={{ opacity: 0, height: 0, y: -8 }}
          transition={{ duration: 0.35, ease: "easeOut" }}
          className="overflow-hidden"
        >
          <Body detail={detail} />
        </motion.div>
      ) : null}
    </AnimatePresence>
  );
}
