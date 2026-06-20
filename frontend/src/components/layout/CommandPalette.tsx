"use client";

import { AlertTriangle, Play } from "lucide-react";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";

import {
  CommandDialog,
  CommandEmpty,
  CommandGroup,
  CommandInput,
  CommandItem,
  CommandList,
} from "@/components/ui/command";
import { NAV } from "@/config/nav";
import { useRuns } from "@/lib/query/hooks";

export function CommandPalette() {
  const [open, setOpen] = useState(false);
  const router = useRouter();
  const runs = useRuns();

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        setOpen((o) => !o);
      }
    };
    const onOpen = () => setOpen(true);
    document.addEventListener("keydown", onKey);
    window.addEventListener("open-command-palette", onOpen);
    return () => {
      document.removeEventListener("keydown", onKey);
      window.removeEventListener("open-command-palette", onOpen);
    };
  }, []);

  const goto = (href: string) => {
    setOpen(false);
    router.push(href);
  };

  const list = runs.data ?? [];
  const failed = list.filter((r) => r.execution_status === "FAILED");

  return (
    <CommandDialog open={open} onOpenChange={setOpen}>
      <CommandInput placeholder="Search runs, failures, Jira, pages…" />
      <CommandList>
        <CommandEmpty>No results found.</CommandEmpty>

        <CommandGroup heading="Pages">
          {NAV.map((n) => (
            <CommandItem key={n.href} value={`page ${n.label}`} onSelect={() => goto(n.href)}>
              <n.icon className="size-4" />
              {n.label}
            </CommandItem>
          ))}
        </CommandGroup>

        {failed.length > 0 ? (
          <CommandGroup heading="Failures">
            {failed.map((r) => (
              <CommandItem
                key={`fail-${r.run_id}`}
                value={`fail ${r.test_name} ${r.run_id} ${r.jira_issue_key ?? ""}`}
                onSelect={() => goto(`/runs/${r.run_id}`)}
              >
                <AlertTriangle className="text-fail size-4" />
                <span className="truncate">{r.test_name}</span>
                {r.jira_issue_key ? (
                  <span className="text-charcoal-500 ml-auto font-mono text-[10px]">
                    {r.jira_issue_key}
                  </span>
                ) : null}
              </CommandItem>
            ))}
          </CommandGroup>
        ) : null}

        <CommandGroup heading="Runs">
          {list.map((r) => (
            <CommandItem
              key={`run-${r.run_id}`}
              value={`run ${r.test_name} ${r.run_id}`}
              onSelect={() => goto(`/runs/${r.run_id}`)}
            >
              <Play className="text-charcoal-400 size-4" />
              <span className="truncate">{r.test_name}</span>
              <span className="text-charcoal-500 ml-auto font-mono text-[10px]">
                {r.run_id.slice(0, 12)}
              </span>
            </CommandItem>
          ))}
        </CommandGroup>
      </CommandList>
    </CommandDialog>
  );
}
