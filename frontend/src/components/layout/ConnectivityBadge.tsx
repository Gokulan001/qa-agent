"use client";

import { useUseMocks } from "@/hooks/useUseMocks";
import { useHealth } from "@/lib/query/hooks";
import { cn } from "@/lib/utils";

export function ConnectivityBadge() {
  const health = useHealth();
  const useMocks = useUseMocks();

  if (useMocks) {
    return (
      <span className="text-recovery bg-recovery/10 ring-recovery/25 inline-flex items-center gap-1.5 rounded-full px-2.5 py-1 font-mono text-[10px] font-medium uppercase tracking-wider ring-1 ring-inset">
        <span className="size-1.5 rounded-full bg-current" />
        Mock data
      </span>
    );
  }

  const ok = health.data?.status === "ok";
  const tone = health.isPending
    ? "text-charcoal-400 bg-white/5 ring-white/10"
    : ok
      ? "text-pass bg-pass/10 ring-pass/25"
      : "text-fail bg-fail/10 ring-fail/25";

  return (
    <span
      className={cn(
        "inline-flex items-center gap-1.5 rounded-full px-2.5 py-1 font-mono text-[10px] font-medium uppercase tracking-wider ring-1 ring-inset",
        tone,
      )}
    >
      <span className={cn("size-1.5 rounded-full bg-current", ok && "animate-pulse")} />
      {health.isPending ? "Connecting" : ok ? "Live" : "Offline"}
    </span>
  );
}
