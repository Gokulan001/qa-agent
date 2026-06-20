"use client";

import { useQueryClient } from "@tanstack/react-query";
import { useEffect, useState } from "react";

import { getUseMocks, setUseMocks } from "@/config/dataSource";
import { useHealth } from "@/lib/query/hooks";
import { cn } from "@/lib/utils";

export function DataSourceToggle() {
  const qc = useQueryClient();
  const [mounted, setMounted] = useState(false);
  const [useMocks, setLocal] = useState(true);
  const health = useHealth();

  useEffect(() => {
    setMounted(true);
    setLocal(getUseMocks());
  }, []);

  const choose = (mocks: boolean) => {
    setUseMocks(mocks);
    setLocal(mocks);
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
