import { formatDuration } from "@/lib/format/duration";
import { cn } from "@/lib/utils";

export function DurationPill({ ms, className }: { ms: number | null | undefined; className?: string }) {
  return (
    <span className={cn("text-charcoal-400 font-mono text-xs tabular-nums", className)}>
      {formatDuration(ms)}
    </span>
  );
}
