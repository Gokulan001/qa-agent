"use client";

import { Check, Copy } from "lucide-react";
import { useState } from "react";

import { cn } from "@/lib/utils";

export function CopyButton({ value, className }: { value: string; className?: string }) {
  const [copied, setCopied] = useState(false);

  const onCopy = async () => {
    try {
      await navigator.clipboard.writeText(value);
      setCopied(true);
      setTimeout(() => setCopied(false), 1400);
    } catch {
      /* clipboard unavailable */
    }
  };

  return (
    <button
      type="button"
      onClick={onCopy}
      className={cn(
        "text-charcoal-400 hover:text-foreground inline-flex size-6 items-center justify-center rounded-md transition-colors hover:bg-white/5",
        className,
      )}
      aria-label="Copy"
    >
      {copied ? <Check className="size-3.5 text-pass" /> : <Copy className="size-3.5" />}
    </button>
  );
}
