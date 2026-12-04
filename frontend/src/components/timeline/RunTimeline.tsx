"use client";

import { AnimatePresence, motion } from "framer-motion";
import {
  ArrowUpRight,
  ChevronDown,
  ClipboardList,
  Flag,
  type LucideIcon,
  Play,
  RefreshCw,
  Search,
  FileText,
  ShieldCheck,
} from "lucide-react";
import Link from "next/link";
import { useState } from "react";

import { DurationPill } from "@/components/primitives/DurationPill";
import { StatusPill, StepStatusPill } from "@/components/primitives/StatusPill";
import type { VisualStatus } from "@/lib/derive/timelineStatus";
import { cn } from "@/lib/utils";
import type { RunDetail } from "@/types/api";

import { buildTimeline, type StationKind, type TimelineStation } from "./buildTimeline";
import { EvidenceThumbnails } from "./EvidenceThumbnails";
import { RecoveryBranch } from "./RecoveryBranch";

const ICON: Record<StationKind, LucideIcon> = {
  planner: ClipboardList,
  executor: Play,
  validation: ShieldCheck,
  recovery: RefreshCw,
  analysis: Search,
  reporter: FileText,
  terminal: Flag,
};

const MARKER: Record<VisualStatus, string> = {
  pass: "border-pass/40 bg-pass/10 text-pass",
  fail: "border-fail/40 bg-fail/10 text-fail",
  recovery: "border-recovery/40 bg-recovery/10 text-recovery",
  running: "border-brand-500/50 bg-brand-500/10 text-brand-400",
  pending: "border-white/10 bg-white/5 text-charcoal-500",
  paused: "border-violet-500/50 bg-violet-500/10 text-violet-300",
  error: "border-amber-500/50 bg-amber-500/10 text-amber-300",
};

function basename(path: string): string {
  return path.split("/").pop() ?? path;
}

export function RunTimeline({ detail }: { detail: RunDetail }) {
  const { stations } = buildTimeline(detail);
  const plannedById = new Map(
    (detail.execution_plan?.planned_steps ?? []).map((p) => [p.step_id, p]),
  );

  const [expanded, setExpanded] = useState<Set<string>>(
    () => new Set(stations.filter((s) => s.status === "fail" || s.status === "recovery").map((s) => s.id)),
  );

  const toggle = (id: string) =>
    setExpanded((prev) => {
      const next = new Set(prev);
      if (next.has(id)) next.delete(id);
      else next.add(id);
      return next;
    });

  return (
    <div className="relative">
      <div className="absolute bottom-4 left-[18px] top-4 w-px bg-white/8" />
      <div className="space-y-3">
        {stations.map((station, i) => {
          const Icon = ICON[station.kind];
          const isOpen = expanded.has(station.id);
          const firstOfKind = stations.findIndex((s) => s.kind === station.kind) === i;
          return (
            <motion.div
              key={station.id}
              id={firstOfKind ? station.kind : undefined}
              initial={{ opacity: 0, y: 10 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ delay: 0.1 + i * 0.06, duration: 0.3 }}
              className="relative pl-12"
            >
              <span
                className={cn(
                  "absolute left-0 top-3 flex size-9 items-center justify-center rounded-full border",
                  MARKER[station.status],
                  station.status === "running" && "animate-pulse",
                )}
              >
                <Icon className="size-4" />
              </span>

              <div className="glass rounded-xl">
                <button
                  type="button"
                  onClick={() => toggle(station.id)}
                  className="flex w-full items-center gap-3 px-4 py-3 text-left"
                >
                  <div className="min-w-0 flex-1">
                    <div className="flex items-center gap-2">
                      <span className="text-sm font-medium capitalize">
                        {station.title.replace(/_/g, " ")}
                      </span>
                      {station.step ? (
                        station.status === "fail" && station.step.execution_status !== "FAILED" ? (
                          <StatusPill tone="fail" label="Verification failed" />
                        ) : (
                          <StepStatusPill status={station.step.execution_status} />
                        )
                      ) : null}
                    </div>
                    {station.subtitle ? (
                      <p className="text-charcoal-400 mt-0.5 truncate text-xs">{station.subtitle}</p>
                    ) : null}
                  </div>
                  {station.step &&
                  station.step.passed_assertion_keys.length + station.step.failed_assertions.length > 0 ? (
                    <span className="flex shrink-0 items-center gap-1.5 font-mono text-[10px]">
                      {station.step.passed_assertion_keys.length > 0 ? (
                        <span className="text-pass">✓{station.step.passed_assertion_keys.length}</span>
                      ) : null}
                      {station.step.failed_assertions.length > 0 ? (
                        <span className="text-fail">✗{station.step.failed_assertions.length}</span>
                      ) : null}
                    </span>
                  ) : null}
                  {station.durationMs != null ? <DurationPill ms={station.durationMs} /> : null}
                  <ChevronDown
                    className={cn(
                      "text-charcoal-500 size-4 shrink-0 transition-transform",
                      isOpen && "rotate-180",
                    )}
                  />
                </button>

                <AnimatePresence initial={false}>
                  {isOpen ? (
                    <motion.div
                      initial={{ height: 0, opacity: 0 }}
                      animate={{ height: "auto", opacity: 1 }}
                      exit={{ height: 0, opacity: 0 }}
                      transition={{ duration: 0.25, ease: [0.16, 1, 0.3, 1] }}
                      className="overflow-hidden"
                    >
                      <div className="border-t border-white/5 px-4 py-3">
                        <StationPanel
                          station={station}
                          detail={detail}
                          plannedExpected={
                            station.step ? plannedById.get(station.step.step_id)?.expected_result : undefined
                          }
                        />
                      </div>
                    </motion.div>
                  ) : null}
                </AnimatePresence>
              </div>
            </motion.div>
          );
        })}
      </div>
    </div>
  );
}

function StationPanel({
  station,
  detail,
  plannedExpected,
}: {
  station: TimelineStation;
  detail: RunDetail;
  plannedExpected?: string;
}) {
  const runId = detail.summary.run_id;

  if (station.kind === "recovery") {
    if (station.recovery) return <RecoveryBranch attempts={station.recovery} />;
    return (
      <p className="text-recovery text-xs">
        {station.aggregateRecovery} recovery attempts — per-attempt detail not exposed by the API.
      </p>
    );
  }

  if (station.kind === "planner" && detail.execution_plan) {
    const plan = detail.execution_plan;
    return (
      <div className="space-y-3">
        <Field label="Test goal" value={plan.test_goal} />
        <div>
          <FieldLabel>Planned steps</FieldLabel>
          <ol className="mt-1 space-y-1">
            {plan.planned_steps.map((p) => (
              <li key={p.step_id} className="text-charcoal-300 flex gap-2 text-xs">
                <span className="text-charcoal-600 font-mono">{p.sequence_number}.</span>
                <span className="font-medium">{p.action_name}</span>
                <span className="text-charcoal-500">— {p.action_description}</span>
              </li>
            ))}
          </ol>
        </div>
        {plan.flow_template_keys.length > 0 ? (
          <div className="flex flex-wrap gap-1.5">
            {plan.flow_template_keys.map((k) => (
              <span key={k} className="text-charcoal-400 rounded bg-white/5 px-2 py-0.5 font-mono text-[10px]">
                {k}
              </span>
            ))}
          </div>
        ) : null}
      </div>
    );
  }

  if (station.kind === "executor" && station.step) {
    const step = station.step;
    return (
      <div className="space-y-3">
        {plannedExpected ? <Field label="Expected" value={plannedExpected} /> : null}
        <Field label="Action result" value={step.execution_message ?? "—"} />
        {step.error_message && step.execution_status !== "FAILED" ? (
          <Field label="Initial failure" value={step.error_message} />
        ) : null}

        {step.failed_assertions.length > 0 && step.execution_status !== "FAILED" ? (
          <p className="text-charcoal-400 text-xs">
            The action ran, but a post-action check failed — this is what failed the step:
          </p>
        ) : null}

        {step.passed_assertion_keys.length > 0 || step.failed_assertions.length > 0 ? (
          <div className="flex flex-wrap gap-1.5">
            {step.passed_assertion_keys.map((k) => (
              <span key={k} className="text-pass bg-pass/10 rounded px-2 py-0.5 font-mono text-[10px]">
                ✓ {k}
              </span>
            ))}
            {step.failed_assertions.map((f) => (
              <span key={f.assertion_id} className="text-fail bg-fail/10 rounded px-2 py-0.5 font-mono text-[10px]">
                ✗ {f.assertion_id}
              </span>
            ))}
          </div>
        ) : null}

        {step.failed_assertions.map((f) => (
          <div key={f.assertion_id} className="border-fail/20 bg-fail/[0.04] rounded-lg border p-3 text-xs">
            <div className="text-fail font-medium">{f.assertion_id}</div>
            <p className="text-charcoal-300 mt-1">{f.failure_reason}</p>
            <div className="text-charcoal-500 mt-2 grid grid-cols-2 gap-2 font-mono text-[10px]">
              <span>expected: {f.expected_value}</span>
              <span>actual: {f.actual_value}</span>
            </div>
          </div>
        ))}

        {step.screenshots.length > 0 ? (
          <EvidenceThumbnails
            runId={runId}
            items={step.screenshots.map((s) => ({ artifact_id: s.artifact_id, label: basename(s.file_path) }))}
          />
        ) : null}
      </div>
    );
  }

  if (station.kind === "analysis" && detail.failure_analysis) {
    const fa = detail.failure_analysis;
    return (
      <div className="space-y-3">
        <Field label="Root cause" value={fa.root_cause_summary} />
        <Field label="Recommended action" value={fa.recommended_next_action} />
        <Link
          href={`/runs/${runId}/analysis`}
          className="text-brand-400 inline-flex items-center gap-1 text-xs hover:text-brand-400/80"
        >
          Full incident report <ArrowUpRight className="size-3" />
        </Link>
      </div>
    );
  }

  if (station.kind === "reporter" && detail.qa_report) {
    return (
      <div className="space-y-3">
        <Field label="Issue" value={detail.qa_report.issue_summary} />
        <Link
          href={`/runs/${runId}/analysis`}
          className="text-brand-400 inline-flex items-center gap-1 text-xs hover:text-brand-400/80"
        >
          View QA report <ArrowUpRight className="size-3" />
        </Link>
      </div>
    );
  }

  if (station.kind === "terminal") {
    return (
      <p className="text-charcoal-400 text-xs">
        {detail.summary.jira_issue_key
          ? `Reported to Jira as ${detail.summary.jira_issue_key}.`
          : detail.jira_error
            ? "The test failed. The Jira ticket could not be created, see the notice above."
            : "Run completed successfully."}
      </p>
    );
  }

  return null;
}

function FieldLabel({ children }: { children: React.ReactNode }) {
  return (
    <span className="text-charcoal-500 text-[10px] font-medium uppercase tracking-wider">{children}</span>
  );
}

function Field({ label, value }: { label: string; value: string }) {
  return (
    <div>
      <FieldLabel>{label}</FieldLabel>
      <p className="text-charcoal-200 mt-0.5 text-xs leading-relaxed">{value}</p>
    </div>
  );
}
