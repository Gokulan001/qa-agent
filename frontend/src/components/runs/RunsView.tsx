"use client";

import { AnimatePresence, motion } from "framer-motion";
import { ListChecks, SearchX } from "lucide-react";
import { useMemo, useState } from "react";

import { QueryBoundary } from "@/components/feedback/QueryBoundary";
import { RunListSkeleton } from "@/components/feedback/Skeletons";
import { EmptyState } from "@/components/primitives/EmptyState";
import { listRow } from "@/motion/variants";
import { useRuns } from "@/lib/query/hooks";
import type { RunSummary } from "@/types/api";
import type { SeverityLevel } from "@/types/enums";

import { RunRow } from "./RunRow";
import { RunsFilterBar, type SortKey, type StatusFilter } from "./RunsFilterBar";

const SEV_RANK: Record<SeverityLevel, number> = { CRITICAL: 4, HIGH: 3, MEDIUM: 2, LOW: 1 };

function sortRuns(runs: RunSummary[], sort: SortKey): RunSummary[] {
  const copy = [...runs];
  if (sort === "recent") {
    return copy.sort((a, b) => new Date(b.started_at).getTime() - new Date(a.started_at).getTime());
  }
  if (sort === "duration") {
    return copy.sort((a, b) => (b.duration_ms ?? 0) - (a.duration_ms ?? 0));
  }
  return copy.sort(
    (a, b) => (b.severity ? SEV_RANK[b.severity] : 0) - (a.severity ? SEV_RANK[a.severity] : 0),
  );
}

const VALID_FILTERS: StatusFilter[] = ["ALL", "NEEDS_REVIEW", "RUNNING", "PAUSED", "COMPLETED", "FAILED", "ERROR"];

/** Seed the status filter from ?status= so the Pending-reviews tile can deep-link here. */
function initialStatus(): StatusFilter {
  if (typeof window === "undefined") return "ALL";
  const s = new URLSearchParams(window.location.search).get("status");
  return s && VALID_FILTERS.includes(s as StatusFilter) ? (s as StatusFilter) : "ALL";
}

export function RunsView() {
  const runs = useRuns();
  const [status, setStatus] = useState<StatusFilter>(initialStatus);
  const [query, setQuery] = useState("");
  const [sort, setSort] = useState<SortKey>("recent");

  const filtered = useMemo(() => {
    const list = runs.data ?? [];
    const q = query.trim().toLowerCase();
    const next = list.filter((r) => {
      if (status === "NEEDS_REVIEW") {
        if (r.review_status !== "PENDING") return false;
      } else if (status !== "ALL" && r.execution_status !== status) {
        return false;
      }
      if (q && !`${r.test_name} ${r.run_id} ${r.user_instruction}`.toLowerCase().includes(q)) {
        return false;
      }
      return true;
    });
    return sortRuns(next, sort);
  }, [runs.data, status, query, sort]);

  return (
    <div className="space-y-5">
      <RunsFilterBar
        status={status}
        onStatus={setStatus}
        query={query}
        onQuery={setQuery}
        sort={sort}
        onSort={setSort}
      />

      <QueryBoundary query={runs} skeleton={<RunListSkeleton count={6} />}>
        {(list) => {
          if (list.length === 0) {
            return (
              <EmptyState
                icon={ListChecks}
                title="No runs yet"
                description="Start a QA run to populate this list."
              />
            );
          }
          if (filtered.length === 0) {
            return (
              <EmptyState
                icon={SearchX}
                title="No matching runs"
                description="Try a different filter or search term."
              />
            );
          }
          return (
            <motion.div layout className="space-y-2">
              <AnimatePresence mode="popLayout">
                {filtered.map((r, i) => (
                  <motion.div
                    key={r.run_id}
                    layout
                    variants={listRow}
                    custom={i}
                    initial="hidden"
                    animate="visible"
                    exit="exit"
                  >
                    <RunRow run={r} />
                  </motion.div>
                ))}
              </AnimatePresence>
            </motion.div>
          );
        }}
      </QueryBoundary>
    </div>
  );
}
