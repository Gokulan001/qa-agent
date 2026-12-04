"use client";

import { Loader2, Ticket, TicketX } from "lucide-react";
import { toast } from "sonner";

import { GlassCard } from "@/components/primitives/GlassCard";
import { Button } from "@/components/ui/button";
import { ApiError } from "@/lib/api/ApiError";
import { useCreateJiraTicket } from "@/lib/query/hooks";
import type { RunDetail } from "@/types/api";

/** Shown when the Jira ticket could not be created. The test result and report are real and unaffected. */
export function JiraBanner({ detail }: { detail: RunDetail }) {
  const create = useCreateJiraTicket(detail.summary.run_id);

  if (!detail.jira_error || detail.summary.jira_issue_key) return null;

  const retry = () =>
    create.mutate(undefined, {
      onSuccess: (result) =>
        result.jira_issue_key
          ? toast.success(`Jira ticket ${result.jira_issue_key} created`)
          : toast.error(result.jira_error ?? "The ticket could not be created."),
      onError: (error) =>
        toast.error(
          error instanceof ApiError && error.status === 409
            ? "A ticket can't be created for this run right now. Refresh the page."
            : "Could not reach the QA Agent API. Try again.",
        ),
    });

  return (
    <GlassCard className="p-5 ring-1 ring-inset ring-amber-500/30">
      <div className="flex items-start gap-3">
        <TicketX className="mt-0.5 size-5 shrink-0 text-amber-300" />
        <div className="min-w-0 flex-1 space-y-2">
          <div className="text-sm font-semibold">The Jira ticket was not created</div>
          <p className="text-charcoal-400 text-xs leading-relaxed">
            The test result, analysis and report are saved and unaffected. Only the ticket failed. Trying again checks
            Jira first, so it will not file a second ticket for this run.
          </p>
          <pre className="text-charcoal-300 max-h-32 overflow-auto rounded-lg bg-black/20 p-3 font-mono text-[11px] leading-relaxed break-words whitespace-pre-wrap">
            {detail.jira_error}
          </pre>
          <div className="pt-1">
            <Button size="sm" onClick={retry} disabled={create.isPending}>
              {create.isPending ? <Loader2 className="size-3.5 animate-spin" /> : <Ticket className="size-3.5" />}
              Create ticket
            </Button>
          </div>
        </div>
      </div>
    </GlassCard>
  );
}
