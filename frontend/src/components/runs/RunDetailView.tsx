"use client";

import { ArrowLeft, FileSearch, Search, Ticket } from "lucide-react";
import Link from "next/link";
import { useParams } from "next/navigation";
import { useEffect, useState } from "react";

import { QueryBoundary } from "@/components/feedback/QueryBoundary";
import { TimelineSkeleton } from "@/components/feedback/Skeletons";
import { CopyButton } from "@/components/primitives/CopyButton";
import { DurationPill } from "@/components/primitives/DurationPill";
import { RelativeTime } from "@/components/primitives/RelativeTime";
import { SeverityBadge } from "@/components/primitives/SeverityBadge";
import { RunStatusPill } from "@/components/primitives/StatusPill";
import { ErrorBanner } from "@/components/runs/ErrorBanner";
import { FallbackBanner } from "@/components/runs/FallbackBanner";
import { JiraBanner } from "@/components/runs/JiraBanner";
import { ReplayMenu, REPLAY_STAGE_LABEL } from "@/components/runs/ReplayMenu";
import { ReviewBanner } from "@/components/runs/ReviewBanner";
import { RunningState } from "@/components/runs/RunningState";
import { SuccessSummary } from "@/components/runs/SuccessSummary";
import { RunTimeline } from "@/components/timeline/RunTimeline";
import { ViewToggle, type ViewMode } from "@/components/timeline/ViewToggle";
import { XRayView } from "@/components/timeline/XRayView";
import { useRunDetail } from "@/lib/query/hooks";
import { useRunStream } from "@/lib/query/useRunStream";
import type { RunDetail } from "@/types/api";

function isTyping(e: KeyboardEvent): boolean {
  const t = e.target as HTMLElement | null;
  return !!t && (t.tagName === "INPUT" || t.tagName === "TEXTAREA" || t.isContentEditable);
}

function RunDetailBody({ detail }: { detail: RunDetail }) {
  const [view, setView] = useState<ViewMode>("timeline");
  const s = detail.summary;
  const running = s.execution_status === "RUNNING";
  const stream = useRunStream(s.run_id, running);
  // Hide timeline while running — old step_results from a previous run would show otherwise.
  const showTimeline = !running;

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.metaKey || e.ctrlKey || isTyping(e)) return;
      if (e.key.toLowerCase() === "x") setView((v) => (v === "xray" ? "timeline" : "xray"));
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);

  useEffect(() => {
    if (view !== "timeline") return;
    const hash = window.location.hash.slice(1);
    if (!hash) return;
    const el = document.getElementById(hash);
    if (el) el.scrollIntoView({ behavior: "smooth", block: "center" });
  }, [view, detail]);

  return (
    <div className="space-y-6">
      <Link
        href="/runs"
        className="text-charcoal-400 hover:text-foreground inline-flex items-center gap-1.5 text-xs transition-colors"
      >
        <ArrowLeft className="size-3.5" />
        Runs
      </Link>

      <div className="flex flex-wrap items-start justify-between gap-4">
        <div className="min-w-0">
          <div className="flex flex-wrap items-center gap-3">
            <h1 className="text-2xl font-semibold tracking-tight">{s.test_name}</h1>
            <SeverityBadge severity={s.severity} />
          </div>
          <div className="text-charcoal-500 mt-1.5 flex items-center gap-1 font-mono text-xs">
            {s.run_id}
            <CopyButton value={s.run_id} />
          </div>
          <p className="text-charcoal-400 mt-2 max-w-2xl text-sm">{s.user_instruction}</p>
          {detail.replay ? (
            <p className="text-charcoal-500 mt-1 text-xs">
              Replay of{" "}
              <Link href={`/runs/${detail.replay.run_id}`} className="text-brand-400 hover:underline">
                {detail.replay.run_id}
              </Link>{" "}
              ({REPLAY_STAGE_LABEL[detail.replay.stage]})
            </p>
          ) : null}
        </div>

        <div className="flex flex-col items-end gap-2">
          <RunStatusPill status={s.execution_status} />
          <div className="text-charcoal-500 flex items-center gap-3 text-xs">
            <DurationPill ms={s.duration_ms} />
            <RelativeTime iso={s.started_at} />
          </div>
          {s.jira_issue_key ? (
            <span className="text-charcoal-300 inline-flex items-center gap-1 rounded-md bg-white/5 px-2 py-1 font-mono text-[11px]">
              <Ticket className="size-3" />
              {s.jira_issue_key}
            </span>
          ) : null}
        </div>
      </div>

      <ErrorBanner detail={detail} />
      <FallbackBanner detail={detail} />
      <JiraBanner detail={detail} />
      <ReviewBanner detail={detail} />
      <SuccessSummary detail={detail} />
      <RunningState detail={detail} stream={stream} />

      {showTimeline ? (
        <>
          <div className="flex flex-wrap items-center justify-between gap-3">
            <ViewToggle value={view} onChange={setView} />
            <div className="flex items-center gap-2">
              <ReplayMenu detail={detail} />
              <Link
                href={`/runs/${s.run_id}/evidence`}
                className="text-charcoal-400 hover:text-foreground inline-flex items-center gap-1.5 rounded-lg border border-white/10 px-3 py-1.5 text-xs transition-colors hover:bg-white/5"
              >
                <FileSearch className="size-3.5" />
                Evidence
              </Link>
              {detail.failure_analysis ? (
                <Link
                  href={`/runs/${s.run_id}/analysis`}
                  className="text-charcoal-400 hover:text-foreground inline-flex items-center gap-1.5 rounded-lg border border-white/10 px-3 py-1.5 text-xs transition-colors hover:bg-white/5"
                >
                  <Search className="size-3.5" />
                  Analysis
                </Link>
              ) : null}
            </div>
          </div>

          {view === "timeline" ? <RunTimeline detail={detail} /> : null}
          {view === "xray" ? <XRayView detail={detail} /> : null}
        </>
      ) : null}
    </div>
  );
}

export function RunDetailView() {
  const params = useParams<{ runId: string }>();
  const runId = params.runId;
  const query = useRunDetail(runId);

  return (
    <QueryBoundary query={query} skeleton={<TimelineSkeleton />}>
      {(detail) => <RunDetailBody detail={detail} />}
    </QueryBoundary>
  );
}
