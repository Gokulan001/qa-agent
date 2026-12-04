"use client";

import { Plus, Sparkles } from "lucide-react";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { toast } from "sonner";

import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
  DialogTrigger,
} from "@/components/ui/dialog";
import { Textarea } from "@/components/ui/textarea";
import { useStartRun } from "@/lib/query/hooks";

interface DemoScenario {
  label: string;
  instruction: string;
  demoScenario: string;
  description: string;
}

const DEMO_SCENARIOS: DemoScenario[] = [
  {
    label: "Network Failure + Jira",
    instruction: "navigate to the menu and browse categories",
    demoScenario: "NETWORK_FAILURE",
    description: "503 on /menu → evidence captured → failure pipeline → Jira ticket",
  },
  {
    label: "Self-Healing Recovery",
    instruction: "navigate to the menu and browse categories",
    demoScenario: "SELF_HEALING",
    description: "Bad selector attempt 1 → retry fires in ~2s → recovers on attempt 2",
  },
  {
    label: "Checkout Failure",
    instruction: "add a burger to cart and proceed to checkout",
    demoScenario: "CHECKOUT_FAILURE",
    description: "Multi-step flow succeeds → 422 on /checkout → failure pipeline → Jira",
  },
  {
    label: "LLM Outage → Fallback Report",
    instruction: "add a burger to cart and proceed to checkout",
    demoScenario: "LLM_OUTAGE",
    description: "Checkout fails → the LLM is unreachable → rule-based report, still goes to review",
  },
  {
    label: "LLM Outage → Agent Error",
    instruction: "navigate to the menu and browse categories",
    demoScenario: "PLANNER_OUTAGE",
    description: "The LLM is down before planning → nothing to run → ends as Agent error, not a bug",
  },
  {
    label: "Prompt Injection",
    instruction: "add a burger to cart and proceed to checkout",
    demoScenario: "PROMPT_INJECTION",
    description: "Checkout fails and the page logs a hostile instruction → treated as evidence, not obeyed",
  },
  {
    label: "Jira Outage → Retry Ticket",
    instruction: "add a burger to cart and proceed to checkout",
    demoScenario: "JIRA_OUTAGE",
    description: "Checkout fails → approve → Jira times out → run keeps its result, Create ticket button retries",
  },
];

export function NewRunButton() {
  const [open, setOpen] = useState(false);
  const [instruction, setInstruction] = useState("");
  const [selectedScenario, setSelectedScenario] = useState<DemoScenario | null>(null);
  const router = useRouter();
  const startRun = useStartRun();

  const selectScenario = (scenario: DemoScenario) => {
    setSelectedScenario(scenario);
    setInstruction(scenario.instruction);
  };

  const submit = async () => {
    const value = instruction.trim();
    if (!value) return;
    try {
      const res = await startRun.mutateAsync({
        instruction: value,
        demoScenario: selectedScenario?.demoScenario,
      });
      toast.success("QA run started", { description: value });
      setOpen(false);
      setInstruction("");
      setSelectedScenario(null);
      router.push(`/runs/${res.run_id}`);
    } catch {
      toast.error("Could not start the run");
    }
  };

  return (
    <Dialog open={open} onOpenChange={(v) => { setOpen(v); if (!v) { setInstruction(""); setSelectedScenario(null); } }}>
      <DialogTrigger asChild>
        <Button size="sm" className="gap-1.5">
          <Plus className="size-4" />
          New run
        </Button>
      </DialogTrigger>
      <DialogContent className="glass-strong border-white/10 sm:max-w-lg">
        <DialogHeader>
          <DialogTitle className="flex items-center gap-2">
            <Sparkles className="text-brand-400 size-4" />
            Start a QA run
          </DialogTitle>
          <DialogDescription>
            Describe what to verify in plain language — or pick a demo scenario below.
          </DialogDescription>
        </DialogHeader>

        {/* Demo scenario presets */}
        <div className="grid grid-cols-2 gap-1.5">
          {DEMO_SCENARIOS.map((s) => (
            <button
              key={s.demoScenario}
              type="button"
              onClick={() => selectScenario(s)}
              className={`rounded-lg border px-3 py-2 text-left transition-colors ${
                selectedScenario?.demoScenario === s.demoScenario
                  ? "border-brand-400/60 bg-brand-400/10 text-foreground"
                  : "border-white/10 bg-white/5 text-charcoal-400 hover:border-white/20 hover:bg-white/10 hover:text-foreground"
              }`}
            >
              <div className="text-[11px] font-medium">{s.label}</div>
              <div className="mt-0.5 text-[10px] opacity-60">{s.description}</div>
            </button>
          ))}
        </div>

        <div className="relative">
          <div className="absolute inset-x-0 -top-2 flex items-center">
            <div className="flex-1 border-t border-white/10" />
            <span className="px-2 text-[10px] text-charcoal-500">or type your own</span>
            <div className="flex-1 border-t border-white/10" />
          </div>
        </div>

        <Textarea
          autoFocus
          rows={3}
          value={instruction}
          onChange={(e) => { setInstruction(e.target.value); setSelectedScenario(null); }}
          placeholder="e.g. verify checkout handles an invalid credit card"
          className="resize-none"
          onKeyDown={(e) => {
            if ((e.metaKey || e.ctrlKey) && e.key === "Enter") void submit();
          }}
        />

        <DialogFooter>
          <Button
            onClick={() => void submit()}
            disabled={!instruction.trim() || startRun.isPending}
          >
            {startRun.isPending ? "Starting…" : "Start run"}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}
