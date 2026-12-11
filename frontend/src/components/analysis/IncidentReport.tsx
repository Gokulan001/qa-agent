"use client";

import { ArrowLeft, BrainCircuit, ChevronDown, FileWarning, Lightbulb, ListOrdered, ShieldAlert } from "lucide-react";
import Link from "next/link";
import { useState } from "react";
import { useParams } from "next/navigation";

import { QueryBoundary } from "@/components/feedback/QueryBoundary";
import { CardSkeleton } from "@/components/feedback/Skeletons";
import { EmptyState } from "@/components/primitives/EmptyState";
import { GlassCard } from "@/components/primitives/GlassCard";
import { SeverityBadge } from "@/components/primitives/SeverityBadge";
import { formatAbsolute } from "@/lib/format/date";
import { pluralize } from "@/lib/format/number";
import { useRunDetail } from "@/lib/query/hooks";
import type { RunDetail } from "@/types/api";

function confidence(detail: RunDetail): number {
  let c = 68;
  if (detail.step_results.some((s) => s.failed_assertions.length > 0)) c += 12;
  const ev = detail.evidence;
  if (ev && (ev.network_logs.length > 0 || ev.console_logs.length > 0)) c += 8;
  if (ev && ev.screenshots.length > 0) c += 6;
  const sev = detail.failure_analysis?.severity_level;
  if (sev === "CRITICAL" || sev === "HIGH") c += 4;
  return Math.min(95, c);
}

function Section({
  icon: Icon,
  title,
  children,
}: {
  icon: typeof ShieldAlert;
  title: string;
  children: React.ReactNode;
}) {
  return (
    <GlassCard className="p-5">
      <div className="text-charcoal-400 mb-3 flex items-center gap-2 text-xs font-medium uppercase tracking-wider">
        <Icon className="size-3.5" />
        {title}
      </div>
      {children}
    </GlassCard>
  );
}

function ReasoningCard({ reasoning }: { reasoning: string }) {
  const [open, setOpen] = useState(false);

  return (
    <GlassCard className="overflow-hidden">
      <button
        onClick={() => setOpen((v) => !v)}
        className="flex w-full items-center justify-between px-5 py-4 text-left"
      >
        <div className="flex items-center gap-2">
          <BrainCircuit className="size-3.5 text-amber-400" />
          <span className="text-charcoal-400 text-xs font-medium uppercase tracking-wider">
            AI Reasoning
          </span>
          <span className="text-charcoal-600 font-mono text-[10px]">
            — captured during analysis
          </span>
        </div>
        <ChevronDown
          className={`text-charcoal-600 size-3.5 transition-transform duration-200 ${open ? "rotate-180" : ""}`}
        />
      </button>

      {open ? (
        <div className="border-t border-white/5 px-5 pb-5 pt-4">
          <p className="text-amber-300/70 font-mono text-xs leading-relaxed whitespace-pre-wrap">
            {reasoning}
          </p>
        </div>
      ) : null}
    </GlassCard>
  );
}

function Report({ detail }: { detail: RunDetail }) {
  const runId = detail.summary.run_id;
  const fa = detail.failure_analysis;
  const qr = detail.qa_report;

  if (!fa) {
    return (
      <EmptyState
        icon={FileWarning}
        title="No incident report"
        description="This run passed — there is nothing to analyze."
        action={
          <Link href={`/runs/${runId}`} className="text-brand-400 text-sm hover:underline">
            Back to run
          </Link>
        }
      />
    );
  }

  const conf = confidence(detail);
  const ev = detail.evidence;

  return (
    <div className="space-y-6">
      <Link
        href={`/runs/${runId}`}
        className="text-charcoal-400 hover:text-foreground inline-flex items-center gap-1.5 text-xs transition-colors"
      >
        <ArrowLeft className="size-3.5" />
        Back to run
      </Link>

      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <p className="text-charcoal-500 font-mono text-[11px] uppercase tracking-[0.18em]">
            Incident report
          </p>
          <h1 className="mt-1 text-2xl font-semibold tracking-tight">{detail.summary.test_name}</h1>
          <p className="text-charcoal-500 mt-1 font-mono text-xs">
            {fa.analysis_id} · {formatAbsolute(fa.generated_at)}
          </p>
        </div>
        <div className="flex items-center gap-2">
          <SeverityBadge severity={fa.severity_level} />
          <span className="text-charcoal-300 rounded-md bg-white/5 px-2 py-0.5 font-mono text-[11px] uppercase">
            {fa.failure_category.replace(/_/g, " ")}
          </span>
        </div>
      </div>

      <div className="grid gap-4 lg:grid-cols-3">
        <div className="space-y-4 lg:col-span-2">
          <Section icon={ShieldAlert} title="Root cause">
            <p className="text-foreground text-sm font-medium leading-relaxed">{fa.root_cause_summary}</p>
            <p className="text-charcoal-300 mt-3 text-sm leading-relaxed">{fa.technical_explanation}</p>
            <p className="text-charcoal-500 mt-3 text-xs">Probable reason: {fa.probable_failure_reason}</p>
          </Section>

          <Section icon={FileWarning} title="Business impact">
            <p className="text-charcoal-200 text-sm leading-relaxed">{fa.business_impact}</p>
          </Section>

          <Section icon={Lightbulb} title="Recommended action">
            <p className="text-charcoal-200 text-sm leading-relaxed">{fa.recommended_next_action}</p>
          </Section>
        </div>

        <div className="space-y-4">
          <GlassCard className="p-5">
            <div className="text-charcoal-400 flex items-center justify-between text-xs font-medium uppercase tracking-wider">
              <span>Confidence</span>
              <span className="text-charcoal-600 normal-case">heuristic</span>
            </div>
            <div className="mt-3 text-3xl font-semibold tabular-nums">{conf}%</div>
            <div className="mt-3 h-1.5 overflow-hidden rounded-full bg-white/5">
              <div
                className="from-brand-500 to-violet-500 h-full rounded-full bg-gradient-to-r"
                style={{ width: `${conf}%` }}
              />
            </div>
            <p className="text-charcoal-500 mt-2 text-[10px]">
              Derived from evidence depth + severity — not a model score.
            </p>
          </GlassCard>

          <GlassCard className="p-5">
            <div className="text-charcoal-400 mb-3 text-xs font-medium uppercase tracking-wider">
              Evidence used
            </div>
            <ul className="text-charcoal-300 space-y-1.5 text-xs">
              <li>{pluralize(ev?.screenshots.length ?? 0, "screenshot")}</li>
              <li>{pluralize(ev?.console_logs.length ?? 0, "console log")}</li>
              <li>{pluralize(ev?.network_logs.length ?? 0, "network record")}</li>
              <li>
                {pluralize(
                  detail.step_results.reduce((n, s) => n + s.failed_assertions.length, 0),
                  "failed assertion",
                )}
              </li>
            </ul>
          </GlassCard>
        </div>
      </div>

      {fa.reasoning ? <ReasoningCard reasoning={fa.reasoning} /> : null}

      {qr ? (
        <Section icon={ListOrdered} title="Reproduction & report">
          <div className="grid gap-5 md:grid-cols-2">
            <div>
              <p className="text-charcoal-500 mb-2 text-[10px] font-medium uppercase tracking-wider">
                Reproduction steps
              </p>
              <ol className="text-charcoal-200 space-y-1.5 text-sm">
                {qr.reproduction_steps.map((step, i) => (
                  <li key={i} className="flex gap-2">
                    <span className="text-charcoal-600 font-mono">{i + 1}.</span>
                    <span>{step}</span>
                  </li>
                ))}
              </ol>
            </div>
            <div className="space-y-3 text-sm">
              <div>
                <p className="text-charcoal-500 text-[10px] font-medium uppercase tracking-wider">Expected</p>
                <p className="text-charcoal-200 mt-0.5">{qr.expected_behavior}</p>
              </div>
              <div>
                <p className="text-charcoal-500 text-[10px] font-medium uppercase tracking-wider">Actual</p>
                <p className="text-charcoal-200 mt-0.5">{qr.actual_behavior}</p>
              </div>
              <div>
                <p className="text-charcoal-500 text-[10px] font-medium uppercase tracking-wider">
                  Recommended fix
                </p>
                <p className="text-pass mt-0.5">{qr.recommended_fix}</p>
              </div>
            </div>
          </div>
        </Section>
      ) : null}
    </div>
  );
}

export function IncidentReport() {
  const { runId } = useParams<{ runId: string }>();
  const query = useRunDetail(runId);

  return (
    <QueryBoundary query={query} skeleton={<CardSkeleton className="h-96" />}>
      {(detail) => <Report detail={detail} />}
    </QueryBoundary>
  );
}
