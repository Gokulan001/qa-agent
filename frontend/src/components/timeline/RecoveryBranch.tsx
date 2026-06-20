"use client";

import { motion } from "framer-motion";
import { Check, RefreshCw, X } from "lucide-react";

import { formatDuration } from "@/lib/format/duration";
import { cn } from "@/lib/utils";
import type { RecoveryAttempt } from "@/types/api";
import type { RecoveryStrategy } from "@/types/enums";

const STRATEGY_LABEL: Record<RecoveryStrategy, string> = {
  wait_and_retry: "Wait & retry",
  scroll_and_retry: "Scroll & retry",
  requery_locator_and_retry: "Re-query locator",
  dismiss_modal_and_retry: "Dismiss modal",
  navigation_recovery: "Navigation recovery",
  reload_and_retry: "Reload & retry",
};

export function RecoveryBranch({ attempts }: { attempts: RecoveryAttempt[] }) {
  return (
    <div className="border-recovery/20 bg-recovery/[0.04] rounded-xl border p-4">
      <div className="text-recovery mb-3 flex items-center gap-2 text-[11px] font-medium uppercase tracking-wide">
        <RefreshCw className="size-3.5" />
        Self-healing recovery
      </div>
      <ol className="space-y-2">
        {attempts.map((a, i) => (
          <motion.li
            key={a.attempt_number}
            initial={{ opacity: 0, x: -8 }}
            animate={{ opacity: 1, x: 0 }}
            transition={{ delay: i * 0.1, duration: 0.25 }}
            className="flex items-center gap-3 rounded-lg bg-white/[0.02] px-3 py-2"
          >
            <span
              className={cn(
                "flex size-5 shrink-0 items-center justify-center rounded-full text-[10px]",
                a.success ? "bg-pass/15 text-pass" : "bg-fail/15 text-fail",
              )}
            >
              {a.success ? <Check className="size-3" /> : <X className="size-3" />}
            </span>
            <span className="text-xs font-medium">
              {STRATEGY_LABEL[a.strategy_used] ?? a.strategy_used}
            </span>
            <span className="text-charcoal-500 font-mono text-[10px] uppercase">{a.failure_type}</span>
            <span className="text-charcoal-500 ml-auto font-mono text-[10px] tabular-nums">
              {formatDuration(a.duration_ms)}
            </span>
          </motion.li>
        ))}
      </ol>
    </div>
  );
}
