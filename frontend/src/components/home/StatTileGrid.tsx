"use client";

import { Activity, CheckCircle2, ClipboardCheck, RefreshCw, Ticket } from "lucide-react";

import { QueryBoundary } from "@/components/feedback/QueryBoundary";
import { StatTileGridSkeleton } from "@/components/feedback/Skeletons";
import { StatTile } from "@/components/primitives/StatTile";
import { passRate, recoverySuccessRate } from "@/lib/derive/stats";
import { formatPercent } from "@/lib/format/number";
import { useStats } from "@/lib/query/hooks";

export function StatTileGrid() {
  const stats = useStats();

  return (
    <QueryBoundary query={stats} skeleton={<StatTileGridSkeleton />}>
      {(s) => (
        <div className="grid grid-cols-2 gap-4 md:grid-cols-3 xl:grid-cols-5">
          <StatTile index={0} label="Total runs" value={s.total_runs} icon={Activity} accent sub="all time" href="/runs" />
          <StatTile
            index={1}
            label="Pass rate"
            value={formatPercent(passRate(s))}
            icon={CheckCircle2}
            sub={`${s.passed} passed · ${s.failed} failed${s.errored > 0 ? ` · ${s.errored} agent errors` : ""}`}
            href="/analytics"
          />
          <StatTile
            index={2}
            label="Recovery rate"
            value={formatPercent(recoverySuccessRate(s))}
            icon={RefreshCw}
            sub={`${s.recovered} self-healed`}
            href="/analytics"
          />
          <StatTile
            index={3}
            label="Pending reviews"
            value={s.pending_reviews}
            icon={ClipboardCheck}
            sub={s.pending_reviews > 0 ? "awaiting your review →" : "awaiting human"}
            href="/runs?status=NEEDS_REVIEW"
          />
          <StatTile index={4} label="Open Jira" value={s.jira_tickets} icon={Ticket} sub="filed tickets" href="https://gokuzilla.atlassian.net/jira/software/projects/KAN/boards/2" />
        </div>
      )}
    </QueryBoundary>
  );
}
