"use client";

import { History, Loader2 } from "lucide-react";
import { useRouter } from "next/navigation";
import { toast } from "sonner";

import { Button } from "@/components/ui/button";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { ApiError } from "@/lib/api/ApiError";
import { useReplayRun } from "@/lib/query/hooks";
import type { RunDetail } from "@/types/api";
import type { ReplayStage } from "@/types/enums";

export const REPLAY_STAGE_LABEL: Record<ReplayStage, string> = {
  execution: "same plan run again",
  analysis: "saved result analyzed again",
};

const OPTIONS: { stage: ReplayStage; title: string; hint: string }[] = [
  {
    stage: "execution",
    title: "Re-run with the same plan",
    hint: "Runs the same steps again as a new run. The planner is skipped.",
  },
  {
    stage: "analysis",
    title: "Re-analyze the saved result",
    hint: "Writes a new analysis and report from the saved evidence. The browser is not used.",
  },
];

/** Starts a new run from a saved stage of this run. The current run is not changed. */
export function ReplayMenu({ detail }: { detail: RunDetail }) {
  const router = useRouter();
  const replay = useReplayRun(detail.summary.run_id);

  const hasPlan = (detail.execution_plan?.planned_steps.length ?? 0) > 0;
  if (detail.summary.execution_status === "RUNNING" || !hasPlan) return null;

  const start = (stage: ReplayStage) =>
    replay.mutate(stage, {
      onSuccess: (data) => {
        toast.success("Replay started");
        router.push(`/runs/${data.run_id}`);
      },
      onError: (error) =>
        toast.error(
          error instanceof ApiError && error.status === 409
            ? "This run can't be replayed from that stage."
            : "Could not start the replay. Try again.",
        ),
    });

  const options = OPTIONS.filter((o) => o.stage === "execution" || detail.failure_analysis != null);

  return (
    <DropdownMenu>
      <DropdownMenuTrigger asChild>
        <Button variant="outline" size="sm" disabled={replay.isPending}>
          {replay.isPending ? <Loader2 className="size-3.5 animate-spin" /> : <History className="size-3.5" />}
          Replay
        </Button>
      </DropdownMenuTrigger>
      <DropdownMenuContent align="end" className="w-72">
        {options.map((o) => (
          <DropdownMenuItem key={o.stage} onSelect={() => start(o.stage)} className="flex-col items-start gap-0.5">
            <span className="text-sm">{o.title}</span>
            <span className="text-charcoal-500 text-[11px] leading-snug">{o.hint}</span>
          </DropdownMenuItem>
        ))}
      </DropdownMenuContent>
    </DropdownMenu>
  );
}
