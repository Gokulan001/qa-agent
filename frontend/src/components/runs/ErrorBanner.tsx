"use client";

import { AlertTriangle, Loader2, RotateCw } from "lucide-react";
import { toast } from "sonner";

import { GlassCard } from "@/components/primitives/GlassCard";
import { Button } from "@/components/ui/button";
import { ApiError } from "@/lib/api/ApiError";
import { useResumeRun } from "@/lib/query/hooks";
import type { RunDetail } from "@/types/api";

const NODE_LABEL: Record<string, string> = {
  test_planner: "Planner",
  test_executor: "Executor",
  execution_validator: "Validator",
  failure_analysis: "Failure analyzer",
  qa_report_generator: "Reporter",
  human_review: "Human review",
  jira_ticket_creator: "Jira ticket creation",
  success_report_generator: "Success report",
};

/** Explains an ERROR run: the agent crashed, so there is no pass/fail verdict on the app. */
export function ErrorBanner({ detail }: { detail: RunDetail }) {
  const resume = useResumeRun(detail.summary.run_id);

  if (detail.summary.execution_status !== "ERROR") return null;

  const node = detail.error?.node;
  const nodeLabel = node ? (NODE_LABEL[node] ?? node) : null;

  const retry = () =>
    resume.mutate(undefined, {
      onSuccess: () => toast.success(`Retrying from ${nodeLabel ?? "the last checkpoint"}…`),
      onError: (error) =>
        toast.error(
          error instanceof ApiError && error.status === 409
            ? "This run can't be retried right now. It may already be running, so refresh the page."
            : "Could not retry the run. Try again.",
        ),
    });

  return (
    <GlassCard className="p-5 ring-1 ring-inset ring-amber-500/30">
      <div className="flex items-start gap-3">
        <AlertTriangle className="mt-0.5 size-5 shrink-0 text-amber-300" />
        <div className="min-w-0 flex-1 space-y-2">
          <div className="text-sm font-semibold">The agent hit an error. This is not a test result.</div>
          <p className="text-charcoal-400 text-xs leading-relaxed">
            The run stopped before it could finish{nodeLabel ? ` (stopped at: ${nodeLabel})` : ""}, so there is no
            verdict on the app under test. Anything captured before the error is shown below.
          </p>
          <pre className="text-charcoal-300 max-h-40 overflow-auto rounded-lg bg-black/20 p-3 font-mono text-[11px] leading-relaxed break-words whitespace-pre-wrap">
            {detail.error?.message ?? "No error details were recorded."}
          </pre>
          {detail.error?.resumable ? (
            <div className="flex flex-wrap items-center gap-3 pt-1">
              <Button size="sm" onClick={retry} disabled={resume.isPending}>
                {resume.isPending ? <Loader2 className="size-3.5 animate-spin" /> : <RotateCw className="size-3.5" />}
                Retry from {nodeLabel ?? "last checkpoint"}
              </Button>
              <span className="text-charcoal-500 text-[11px]">
                Picks up where it stopped: earlier steps and their results are kept, not re-run.
              </span>
            </div>
          ) : null}
        </div>
      </div>
    </GlassCard>
  );
}
