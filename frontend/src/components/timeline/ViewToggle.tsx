"use client";

import { List, ScanLine, type LucideIcon } from "lucide-react";

import { cn } from "@/lib/utils";

export type ViewMode = "timeline" | "xray";

const OPTS: { k: ViewMode; label: string; icon: LucideIcon }[] = [
  { k: "timeline", label: "Timeline", icon: List },
  { k: "xray", label: "X-Ray", icon: ScanLine },
];

export function ViewToggle({ value, onChange }: { value: ViewMode; onChange: (v: ViewMode) => void }) {
  return (
    <div className="flex gap-1 rounded-lg bg-white/[0.03] p-1">
      {OPTS.map((o) => (
        <button
          key={o.k}
          type="button"
          onClick={() => onChange(o.k)}
          className={cn(
            "flex items-center gap-1.5 rounded-md px-3 py-1.5 text-xs font-medium transition-colors",
            value === o.k ? "text-foreground bg-white/10" : "text-charcoal-400 hover:text-foreground",
          )}
        >
          <o.icon className="size-3.5" />
          {o.label}
        </button>
      ))}
    </div>
  );
}
