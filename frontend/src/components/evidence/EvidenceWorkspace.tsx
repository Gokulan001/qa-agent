"use client";

import { ArrowLeft, ImageOff, Search } from "lucide-react";
import Link from "next/link";
import { useParams } from "next/navigation";

import { QueryBoundary } from "@/components/feedback/QueryBoundary";
import { CardSkeleton } from "@/components/feedback/Skeletons";
import { EmptyState } from "@/components/primitives/EmptyState";
import { GlassCard } from "@/components/primitives/GlassCard";
import { SeverityBadge } from "@/components/primitives/SeverityBadge";
import { EvidenceThumbnails } from "@/components/timeline/EvidenceThumbnails";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { useEvidence, useRunDetail } from "@/lib/query/hooks";

import { ConsoleLogPanel } from "./ConsoleLogPanel";
import { NetworkLogPanel } from "./NetworkLogPanel";

export function EvidenceWorkspace() {
  const { runId } = useParams<{ runId: string }>();
  const evidence = useEvidence(runId);
  const detail = useRunDetail(runId);
  const fa = detail.data?.failure_analysis;

  return (
    <div className="space-y-6">
      <Link
        href={`/runs/${runId}`}
        className="text-charcoal-400 hover:text-foreground inline-flex items-center gap-1.5 text-xs transition-colors"
      >
        <ArrowLeft className="size-3.5" />
        Back to run
      </Link>

      <div>
        <h1 className="text-2xl font-semibold tracking-tight">Evidence Explorer</h1>
        <p className="text-charcoal-400 mt-1 text-sm">Screenshots, console output, and network failures.</p>
      </div>

      <div className="grid gap-6 lg:grid-cols-3">
        <div className="lg:col-span-2">
          <QueryBoundary query={evidence} skeleton={<CardSkeleton />}>
            {(ev) => (
              <Tabs defaultValue="screenshots">
                <TabsList>
                  <TabsTrigger value="screenshots">Screenshots · {ev.screenshots.length}</TabsTrigger>
                  <TabsTrigger value="console">Console · {ev.console_logs.length}</TabsTrigger>
                  <TabsTrigger value="network">Network · {ev.network_logs.length}</TabsTrigger>
                </TabsList>

                <TabsContent value="screenshots" className="mt-4">
                  {ev.screenshots.length > 0 ? (
                    <EvidenceThumbnails
                      runId={runId}
                      items={ev.screenshots.map((s) => ({ artifact_id: s.artifact_id, label: s.name }))}
                    />
                  ) : (
                    <EmptyState icon={ImageOff} title="No screenshots" description="No screenshots were captured for this run." />
                  )}
                </TabsContent>

                <TabsContent value="console" className="mt-4">
                  <ConsoleLogPanel logs={ev.console_logs} />
                </TabsContent>

                <TabsContent value="network" className="mt-4">
                  <NetworkLogPanel logs={ev.network_logs} />
                </TabsContent>
              </Tabs>
            )}
          </QueryBoundary>
        </div>

        <aside>
          <GlassCard className="p-5">
            <div className="text-charcoal-400 mb-3 flex items-center gap-2 text-xs font-medium uppercase tracking-wider">
              <Search className="size-3.5" />
              AI analysis
            </div>
            {fa ? (
              <div className="space-y-3">
                <SeverityBadge severity={fa.severity_level} />
                <p className="text-charcoal-200 text-sm leading-relaxed">{fa.root_cause_summary}</p>
                <p className="text-charcoal-400 text-xs">{fa.recommended_next_action}</p>
                <Link
                  href={`/runs/${runId}/analysis`}
                  className="text-brand-400 inline-flex items-center gap-1 text-xs hover:text-brand-400/80"
                >
                  Full incident report →
                </Link>
              </div>
            ) : (
              <p className="text-charcoal-500 text-xs">No failure analysis — this run passed.</p>
            )}
          </GlassCard>
        </aside>
      </div>
    </div>
  );
}
