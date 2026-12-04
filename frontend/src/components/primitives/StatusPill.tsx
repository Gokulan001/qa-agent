import { runVisualStatus, stepVisualStatus, type VisualStatus } from "@/lib/derive/timelineStatus";
import { cn } from "@/lib/utils";
import type { RunExecutionStatus, StepExecutionStatus } from "@/types/enums";

const TONE: Record<VisualStatus, string> = {
  pass: "text-pass bg-pass/12 ring-pass/25",
  fail: "text-fail bg-fail/12 ring-fail/25",
  recovery: "text-recovery bg-recovery/12 ring-recovery/25",
  running: "text-brand-400 bg-brand-500/12 ring-brand-500/30",
  pending: "text-charcoal-400 bg-white/5 ring-white/10",
  paused: "text-violet-300 bg-violet-500/12 ring-violet-500/30",
  error: "text-amber-300 bg-amber-500/12 ring-amber-500/30",
};

export function StatusPill({
  tone,
  label,
  pulse,
  className,
}: {
  tone: VisualStatus;
  label: string;
  pulse?: boolean;
  className?: string;
}) {
  return (
    <span
      className={cn(
        "inline-flex items-center gap-1.5 rounded-full px-2.5 py-0.5 text-xs font-medium ring-1 ring-inset",
        TONE[tone],
        className,
      )}
    >
      <span className={cn("size-1.5 rounded-full bg-current", pulse && "animate-pulse")} />
      {label}
    </span>
  );
}

const RUN_LABELS: Record<RunExecutionStatus, string> = {
  RUNNING: "Running",
  PAUSED: "Needs review",
  COMPLETED: "Completed",
  FAILED: "Failed",
  ERROR: "Agent error",
};

export function RunStatusPill({ status, className }: { status: RunExecutionStatus; className?: string }) {
  return (
    <StatusPill
      tone={runVisualStatus(status)}
      label={RUN_LABELS[status]}
      pulse={status === "RUNNING" || status === "PAUSED"}
      className={className}
    />
  );
}

const STEP_LABELS: Record<StepExecutionStatus, string> = {
  PENDING: "Pending",
  RUNNING: "Running",
  PASSED: "Passed",
  COMPLETED: "Passed",
  FAILED: "Failed",
};

export function StepStatusPill({ status, className }: { status: StepExecutionStatus; className?: string }) {
  return (
    <StatusPill
      tone={stepVisualStatus(status)}
      label={STEP_LABELS[status]}
      pulse={status === "RUNNING"}
      className={className}
    />
  );
}
