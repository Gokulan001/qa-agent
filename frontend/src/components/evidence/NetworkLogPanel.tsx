"use client";

import { Network } from "lucide-react";
import { useState } from "react";

import { EmptyState } from "@/components/primitives/EmptyState";
import { SeverityBadge } from "@/components/primitives/SeverityBadge";
import { cn } from "@/lib/utils";
import type { NetworkLogArtifact } from "@/types/api";

function statusColor(code: number): string {
  if (code >= 500) return "text-fail";
  if (code >= 400) return "text-recovery";
  return "text-pass";
}

export function NetworkLogPanel({ logs }: { logs: NetworkLogArtifact[] }) {
  const [highOnly, setHighOnly] = useState(true);

  if (logs.length === 0) {
    return <EmptyState icon={Network} title="No network failures" description="No failed requests were captured." />;
  }

  const shown = highOnly
    ? logs.filter((l) => l.severity === "HIGH" || l.severity === "CRITICAL")
    : logs;

  return (
    <div className="space-y-3">
      <label className="text-charcoal-400 flex items-center gap-2 text-xs">
        <input
          type="checkbox"
          checked={highOnly}
          onChange={(e) => setHighOnly(e.target.checked)}
          className="accent-brand-500"
        />
        High &amp; critical only
      </label>

      {shown.length === 0 ? (
        <p className="text-charcoal-500 px-1 text-xs">No high/critical requests — uncheck to see all.</p>
      ) : (
        <div className="space-y-1.5">
          {shown.map((l) => (
            <div key={l.request_id} className="flex items-center gap-3 rounded-lg bg-black/20 px-3 py-2 font-mono text-xs">
              <span className="text-charcoal-400 w-12 shrink-0 uppercase">{l.http_method}</span>
              <span className={cn("w-10 shrink-0 font-semibold tabular-nums", statusColor(l.status_code))}>
                {l.status_code}
              </span>
              <span className="text-charcoal-200 min-w-0 flex-1 truncate">{l.request_url}</span>
              {l.occurrence_count > 1 ? (
                <span className="text-charcoal-500 shrink-0">×{l.occurrence_count}</span>
              ) : null}
              <SeverityBadge severity={l.severity} className="shrink-0" />
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
