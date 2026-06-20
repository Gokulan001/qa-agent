"use client";

import { Search } from "lucide-react";

export function CommandTrigger() {
  return (
    <button
      type="button"
      onClick={() => window.dispatchEvent(new Event("open-command-palette"))}
      className="text-charcoal-400 hover:text-foreground hidden items-center gap-2 rounded-lg border border-white/10 bg-white/[0.02] px-3 py-1.5 text-xs transition-colors hover:bg-white/5 sm:flex"
    >
      <Search className="size-3.5" />
      <span>Search</span>
      <kbd className="rounded bg-white/5 px-1.5 py-0.5 font-mono text-[10px]">⌘K</kbd>
    </button>
  );
}
