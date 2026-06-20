"use client";

import { ListChecks } from "lucide-react";
import Link from "next/link";

import { QueryBoundary } from "@/components/feedback/QueryBoundary";
import { RunListSkeleton } from "@/components/feedback/Skeletons";
import { EmptyState } from "@/components/primitives/EmptyState";
import { SectionHeader } from "@/components/primitives/SectionHeader";
import { RunRow } from "@/components/runs/RunRow";
import { useRuns } from "@/lib/query/hooks";

export function RecentRunsMonitor() {
  const runs = useRuns();

  return (
    <section className="space-y-3">
      <SectionHeader
        title="Recent runs"
        action={
          <Link href="/runs" className="text-charcoal-400 hover:text-foreground text-xs transition-colors">
            View all →
          </Link>
        }
      />
      <QueryBoundary query={runs} skeleton={<RunListSkeleton count={5} />}>
        {(list) =>
          list.length === 0 ? (
            <EmptyState icon={ListChecks} title="No runs yet" description="Start a QA run to see it here." />
          ) : (
            <div className="space-y-2">
              {list.slice(0, 5).map((r) => (
                <RunRow key={r.run_id} run={r} />
              ))}
            </div>
          )
        }
      </QueryBoundary>
    </section>
  );
}
