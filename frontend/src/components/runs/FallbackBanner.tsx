import { Info } from "lucide-react";

import { GlassCard } from "@/components/primitives/GlassCard";
import type { RunDetail } from "@/types/api";

const NODE_LABEL: Record<string, string> = {
  failure_analyzer: "failure analysis",
  reporter: "QA report",
};

/** Shown when the LLM call failed and a rule-based summary was used. The test result itself is real. */
export function FallbackBanner({ detail }: { detail: RunDetail }) {
  const fallbacks = detail.fallbacks ?? [];
  if (fallbacks.length === 0) return null;

  const parts = fallbacks.map((f) => NODE_LABEL[f.node] ?? f.node).join(" and ");

  return (
    <GlassCard className="p-5 ring-1 ring-inset ring-amber-500/20">
      <div className="flex items-start gap-3">
        <Info className="mt-0.5 size-5 shrink-0 text-amber-300" />
        <div className="min-w-0 space-y-2">
          <div className="text-sm font-semibold">The LLM was unavailable: the {parts} is rule-based</div>
          <p className="text-charcoal-400 text-xs leading-relaxed">
            The test result and evidence below are real. The LLM could not write the {parts}, so a summary built only from
            recorded facts was used instead. Rerun the test once the provider is back to get the full analysis.
          </p>
          <ul className="text-charcoal-500 space-y-0.5 text-[11px]">
            {fallbacks.map((f) => (
              <li key={f.node}>{f.reason}</li>
            ))}
          </ul>
        </div>
      </div>
    </GlassCard>
  );
}
