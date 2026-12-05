"use client";

import { useQueryClient } from "@tanstack/react-query";
import { useSyncExternalStore } from "react";

import { setUseMocks } from "@/config/dataSource";
import { useUseMocks } from "@/hooks/useUseMocks";
import { useHealth } from "@/lib/query/hooks";
import { cn } from "@/lib/utils";

const noopSubscribe = () => () => {};

export function DataSourceToggle() {
  const qc = useQueryClient();
  // false on the server and during hydration, true afterwards: localStorage is client-only.
  const mounted = useSyncExternalStore(noopSubscribe, () => true, () => false);
  const useMocks = useUseMocks();
  const health = useHealth();

  const choose = (mocks: boolean) => {
    setUseMocks(mocks);
    void qc.invalidateQueries();
  };

  // Avoid hydration mismatch (localStorage is client-only).
  if (!mounted) return <div className="h-7 w-[5.5rem]" />;

  const liveOk = health.data?.status === "ok";

  return (
    <div className="flex items-center gap-0.5 rounded-lg bg-white/[0.03] p-0.5 font-mono text-[10px] font-medium uppercase tracking-wider ring-1 ring-white/5">
      <button
        type="button"
        onClick={() => choose(true)}
        className={cn(
          "rounded-md px-2 py-1 transition-colors",
          useMocks ? "text-recovery bg-recovery/15" : "text-charcoal-500 hover:text-foreground",
        )}
      >
        Mock
      </button>
      <button
        type="button"
        onClick={() => choose(false)}
        className={cn(
          "flex items-center gap-1 rounded-md px-2 py-1 transition-colors",
          !useMocks
            ? liveOk
              ? "text-pass bg-pass/15"
              : "text-fail bg-fail/15"
            : "text-charcoal-500 hover:text-foreground",
        )}
      >
        {!useMocks ? (
          <span className={cn("size-1.5 rounded-full bg-current", liveOk && "animate-pulse")} />
        ) : null}
        Live
      </button>
    </div>
  );
}
