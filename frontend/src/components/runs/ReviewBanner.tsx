"use client";

import { AnimatePresence, motion } from "framer-motion";
import { Check, Lightbulb, Loader2, RotateCw, ShieldAlert, Sparkles, Wrench } from "lucide-react";
import { useState } from "react";
import { toast } from "sonner";

import { GlassCard } from "@/components/primitives/GlassCard";
import { SeverityBadge } from "@/components/primitives/SeverityBadge";
import { buildJourney } from "@/components/timeline/buildTimeline";
import { StationStrip } from "@/components/timeline/StationStrip";
import { Button } from "@/components/ui/button";
import { Textarea } from "@/components/ui/textarea";
import { pluralize } from "@/lib/format/number";
import { useSubmitDecision } from "@/lib/query/hooks";
import type { RunDetail } from "@/types/api";
import type { HumanReviewAction } from "@/types/enums";

const RESUMING_COPY: Record<HumanReviewAction, string> = {
  APPROVED: "Filing the report and closing out the run…",
  RERUN_EXECUTION: "Re-running the same plan…",
  REPLAN_AND_RERUN: "Regenerating the plan and re-running…",
  MODIFY_REPORT: "Updating the report…",
};

const ACTION_LABEL: Record<HumanReviewAction, string> = {
  APPROVED: "Approve report",
  RERUN_EXECUTION: "Rerun test",
  REPLAN_AND_RERUN: "AI Replan",
  MODIFY_REPORT: "Modify report",
};

function Fact({ label, value }: { label: string; value: string | number }) {
  return (
    <div>
      <div className="text-charcoal-500 text-[10px] font-medium uppercase tracking-wider">{label}</div>
      <div className="text-charcoal-200 mt-0.5 text-sm tabular-nums">{value}</div>
    </div>
  );
}

/** Shown after a decision is submitted, while the agent resumes in the background. */
function Resuming({ action, comments }: { action: HumanReviewAction; comments: string }) {
  return (
    <div className="flex flex-col items-center gap-3 py-6 text-center">
      <Loader2 className="size-6 animate-spin text-violet-300" />
      <div>
        <div className="text-sm font-semibold">{RESUMING_COPY[action]}</div>
        <div className="text-charcoal-500 mx-auto mt-1 max-w-sm text-xs leading-relaxed">
          The agent is working — this can take a minute. This page updates itself when the new result
          lands; you don&apos;t need to refresh.
        </div>
      </div>
      <div className="text-charcoal-400 mt-1 flex flex-wrap items-center justify-center gap-2 text-[11px]">
        <span className="rounded-full bg-violet-500/12 px-2 py-0.5 text-violet-300 ring-1 ring-inset ring-violet-500/30">
          You chose: {ACTION_LABEL[action]}
        </span>
        {comments ? <span className="text-charcoal-500 italic">“{comments}”</span> : null}
      </div>
    </div>
  );
}

function Content({ detail }: { detail: RunDetail }) {
  const runId = detail.summary.run_id;
  const fa = detail.failure_analysis;
  const ev = detail.evidence;
  const recoveryCount = detail.summary.recovery_count;
  const failedAssertions = detail.step_results.reduce((n, s) => n + s.failed_assertions.length, 0);

  const [comments, setComments] = useState("");
  const [instruction, setInstruction] = useState("");
  const [submitting, setSubmitting] = useState<HumanReviewAction | null>(null);
  const [decided, setDecided] = useState<HumanReviewAction | null>(null);

  const mutation = useSubmitDecision(runId);
  const busy = submitting !== null;

  const decide = (action: HumanReviewAction) => {
    setSubmitting(action);
    mutation.mutate(
      {
        action,
        comments: comments.trim() || null,
        new_instruction: action === "REPLAN_AND_RERUN" ? instruction.trim() || null : null,
      },
      {
        onSuccess: () => {
          toast.success("Decision submitted — the agent is resuming.");
          setDecided(action);
        },
        onError: () => {
          toast.error("Could not submit the decision. Try again.");
          setSubmitting(null);
        },
      },
    );
  };

  return (
    <>
      <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-2.5">
          <span className="text-violet-300 ring-violet-500/30 bg-violet-500/10 flex size-8 items-center justify-center rounded-lg ring-1 ring-inset">
            <ShieldAlert className="size-4" />
          </span>
          <div>
            <div className="text-sm font-semibold">
              {decided ? "Decision submitted" : "Human review required"}
            </div>
            <div className="text-charcoal-500 text-xs">
              {decided
                ? "Sit tight — the agent is back at work."
                : "The agent paused and is waiting on your call."}
            </div>
          </div>
        </div>
        <SeverityBadge severity={detail.summary.severity} />
      </div>

      {decided ? <Resuming action={decided} comments={comments.trim()} /> : (
    <div className="grid gap-5 lg:grid-cols-[minmax(0,1fr)_20rem]">
      {/* Left — the 5-second scan */}
      <div className="space-y-4">
        <div className="grid grid-cols-2 gap-4 sm:grid-cols-3">
          <Fact label="Failure category" value={(fa?.failure_category ?? "—").replace(/_/g, " ")} />
          <Fact label="Recovery attempts" value={recoveryCount} />
          <Fact label="Failed assertions" value={failedAssertions} />
        </div>

        {fa ? (
          <div className="space-y-3">
            <div>
              <div className="text-charcoal-500 mb-1 flex items-center gap-1.5 text-[10px] font-medium uppercase tracking-wider">
                <ShieldAlert className="size-3" /> Root cause
              </div>
              <p className="text-foreground text-sm leading-relaxed">{fa.root_cause_summary}</p>
            </div>
            <div>
              <div className="text-charcoal-500 mb-1 flex items-center gap-1.5 text-[10px] font-medium uppercase tracking-wider">
                <Lightbulb className="size-3" /> Recommended action
              </div>
              <p className="text-charcoal-200 text-sm leading-relaxed">{fa.recommended_next_action}</p>
            </div>
          </div>
        ) : null}

        <StationStrip stages={buildJourney(detail)} />

        <p className="text-charcoal-500 text-[11px]">
          {pluralize(ev?.screenshots.length ?? 0, "screenshot")} · {ev?.console_logs.length ?? 0} console ·{" "}
          {pluralize(ev?.network_logs.length ?? 0, "network record")} captured below.
        </p>
      </div>

      {/* Right — the decision panel */}
      <div className="border-t border-white/5 pt-4 lg:border-l lg:border-t-0 lg:pl-5 lg:pt-0">
        <div className="text-charcoal-400 mb-3 text-xs font-medium uppercase tracking-wider">
          Your decision
        </div>

        <Textarea
          value={comments}
          onChange={(e) => setComments(e.target.value)}
          placeholder="Reviewer comments (optional)"
          disabled={busy}
          className="min-h-[60px] resize-none text-sm"
        />

        <Textarea
          value={instruction}
          onChange={(e) => setInstruction(e.target.value)}
          placeholder="New instruction — replan only (blank keeps the original goal)"
          disabled={busy}
          className="mt-2 min-h-[52px] resize-none text-sm"
        />

        <div className="mt-4 flex flex-col gap-2">
          <Button
            variant="default"
            size="lg"
            disabled={busy}
            onClick={() => decide("RERUN_EXECUTION")}
            className="w-full justify-center"
          >
            {submitting === "RERUN_EXECUTION" ? (
              <Loader2 className="size-4 animate-spin" />
            ) : (
              <RotateCw className="size-4" />
            )}
            Rerun test
          </Button>

          <Button
            size="lg"
            disabled={busy}
            onClick={() => decide("REPLAN_AND_RERUN")}
            className="from-brand-500 to-violet-500 w-full justify-center bg-gradient-to-r text-white hover:opacity-90"
          >
            {submitting === "REPLAN_AND_RERUN" ? (
              <Loader2 className="size-4 animate-spin" />
            ) : (
              <Sparkles className="size-4" />
            )}
            AI Replan
          </Button>

          <Button
            variant="secondary"
            size="lg"
            disabled={busy}
            onClick={() => decide("APPROVED")}
            className="w-full justify-center"
          >
            {submitting === "APPROVED" ? (
              <Loader2 className="size-4 animate-spin" />
            ) : (
              <Check className="size-4" />
            )}
            Approve report
          </Button>
        </div>

        <p className="text-charcoal-500 mt-3 flex items-start gap-1.5 text-[10px] leading-relaxed">
          <Wrench className="mt-0.5 size-3 shrink-0" />
          Rerun replays the same plan · Replan regenerates the plan with your context · Approve files the
          report as-is.
        </p>
      </div>
    </div>
      )}
    </>
  );
}

/** Slides down on the Run Detail page when the agent is paused awaiting a human decision. */
export function ReviewBanner({ detail }: { detail: RunDetail }) {
  const pending = detail.summary.review_status === "PENDING";

  return (
    <AnimatePresence initial={false}>
      {pending ? (
        <motion.div
          key="review-banner"
          initial={{ opacity: 0, height: 0, y: -8 }}
          animate={{ opacity: 1, height: "auto", y: 0 }}
          exit={{ opacity: 0, height: 0, y: -8 }}
          transition={{ duration: 0.35, ease: "easeOut" }}
          className="overflow-hidden"
        >
          <GlassCard strong className="ring-violet-500/30 relative overflow-hidden p-5 ring-1 ring-inset">
            <div className="from-violet-500/60 to-brand-500/60 absolute inset-x-0 top-0 h-px bg-gradient-to-r" />
            <Content
              key={detail.step_results[detail.step_results.length - 1]?.completed_at ?? "empty"}
              detail={detail}
            />
          </GlassCard>
        </motion.div>
      ) : null}
    </AnimatePresence>
  );
}
