"use client";

import { Terminal } from "lucide-react";

import { EmptyState } from "@/components/primitives/EmptyState";
import { SeverityBadge } from "@/components/primitives/SeverityBadge";
import { cn } from "@/lib/utils";
import type { ConsoleLogArtifact } from "@/types/api";

const LEVEL: Record<string, string> = {
  error: "text-fail",
  warning: "text-recovery",
  info: "text-sev-low",
  log: "text-charcoal-400",
};

export function ConsoleLogPanel({ logs }: { logs: ConsoleLogArtifact[] }) {
  if (logs.length === 0) {
    return <EmptyState icon={Terminal} title="No console logs" description="This run captured no console output." />;
  }

  return (
    <div className="space-y-1.5">
      {logs.map((l) => (
        <div key={l.log_id} className="flex items-start gap-3 rounded-lg bg-black/20 px-3 py-2 font-mono text-xs">
          <span className={cn("shrink-0 uppercase", LEVEL[l.log_level] ?? "text-charcoal-400")}>
            {l.log_level}
          </span>
          <span className="text-charcoal-200 min-w-0 flex-1 break-words">{l.message}</span>
          {l.occurrence_count > 1 ? (
            <span className="text-charcoal-500 shrink-0">×{l.occurrence_count}</span>
          ) : null}
          <SeverityBadge severity={l.severity} className="shrink-0" />
        </div>
      ))}
    </div>
  );
}
