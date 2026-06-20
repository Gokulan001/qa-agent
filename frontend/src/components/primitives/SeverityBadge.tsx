import { cn } from "@/lib/utils";
import type { SeverityLevel } from "@/types/enums";

const SEV: Record<SeverityLevel, { label: string; cls: string }> = {
  LOW: { label: "Low", cls: "text-sev-low bg-sev-low/10 ring-sev-low/30" },
  MEDIUM: { label: "Medium", cls: "text-sev-med bg-sev-med/10 ring-sev-med/30" },
  HIGH: { label: "High", cls: "text-sev-high bg-sev-high/10 ring-sev-high/30" },
  CRITICAL: { label: "Critical", cls: "text-sev-crit bg-sev-crit/12 ring-sev-crit/35" },
};

export function SeverityBadge({
  severity,
  className,
}: {
  severity: SeverityLevel | null | undefined;
  className?: string;
}) {
  if (!severity) return null;
  const { label, cls } = SEV[severity];
  return (
    <span
      className={cn(
        "inline-flex items-center rounded-md px-2 py-0.5 font-mono text-[11px] font-medium uppercase tracking-wide ring-1 ring-inset",
        cls,
        className,
      )}
    >
      {label}
    </span>
  );
}
