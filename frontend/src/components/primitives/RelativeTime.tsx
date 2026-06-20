"use client";

import { formatAbsolute, formatRelativeTime } from "@/lib/format/date";
import { cn } from "@/lib/utils";

export function RelativeTime({ iso, className }: { iso: string | null | undefined; className?: string }) {
  if (!iso) return <span className={className}>—</span>;
  return (
    <time dateTime={iso} title={formatAbsolute(iso)} className={cn("tabular-nums", className)}>
      {formatRelativeTime(iso)}
    </time>
  );
}
