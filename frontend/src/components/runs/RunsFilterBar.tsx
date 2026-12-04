"use client";

import { Search } from "lucide-react";

import { Input } from "@/components/ui/input";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { cn } from "@/lib/utils";
import type { RunExecutionStatus } from "@/types/enums";

export type StatusFilter = "ALL" | "NEEDS_REVIEW" | RunExecutionStatus;
export type SortKey = "recent" | "duration" | "severity";

const TABS: { key: StatusFilter; label: string }[] = [
  { key: "ALL", label: "All" },
  { key: "NEEDS_REVIEW", label: "Needs review" },
  { key: "RUNNING", label: "Running" },
  { key: "COMPLETED", label: "Passed" },
  { key: "FAILED", label: "Failed" },
  { key: "ERROR", label: "Agent error" },
];

export function RunsFilterBar({
  status,
  onStatus,
  query,
  onQuery,
  sort,
  onSort,
}: {
  status: StatusFilter;
  onStatus: (s: StatusFilter) => void;
  query: string;
  onQuery: (q: string) => void;
  sort: SortKey;
  onSort: (s: SortKey) => void;
}) {
  return (
    <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
      <div className="flex gap-1 rounded-lg bg-white/[0.03] p-1">
        {TABS.map((t) => (
          <button
            key={t.key}
            type="button"
            onClick={() => onStatus(t.key)}
            className={cn(
              "rounded-md px-3 py-1.5 text-xs font-medium transition-colors",
              status === t.key
                ? "text-foreground bg-white/10"
                : "text-charcoal-400 hover:text-foreground",
            )}
          >
            {t.label}
          </button>
        ))}
      </div>

      <div className="flex items-center gap-2">
        <div className="relative">
          <Search className="text-charcoal-500 pointer-events-none absolute left-2.5 top-1/2 size-3.5 -translate-y-1/2" />
          <Input
            value={query}
            onChange={(e) => onQuery(e.target.value)}
            placeholder="Filter runs…"
            className="h-9 w-full pl-8 sm:w-56"
          />
        </div>
        <Select value={sort} onValueChange={(v) => onSort(v as SortKey)}>
          <SelectTrigger className="h-9 w-36">
            <SelectValue />
          </SelectTrigger>
          <SelectContent>
            <SelectItem value="recent">Most recent</SelectItem>
            <SelectItem value="duration">Longest</SelectItem>
            <SelectItem value="severity">Severity</SelectItem>
          </SelectContent>
        </Select>
      </div>
    </div>
  );
}
