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

const SUGGESTIONS = [
  "verify checkout shows an error for an invalid credit card",
  "add a burger to the cart and verify it appears",
  "browse the burgers category and verify items load",
];

export function NewRunButton() {
  const [open, setOpen] = useState(false);
  const [instruction, setInstruction] = useState("");
  const router = useRouter();
  const startRun = useStartRun();

  const submit = async () => {
    const value = instruction.trim();
    if (!value) return;
    try {
      const res = await startRun.mutateAsync(value);
      toast.success("QA run started", { description: value });
      setOpen(false);
      setInstruction("");
      router.push(`/runs/${res.run_id}`);
    } catch {
      toast.error("Could not start the run");
    }
  };

  return (
    <Dialog open={open} onOpenChange={setOpen}>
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
            Describe what to verify in plain language — the agent plans, executes, and analyzes it.
          </DialogDescription>
        </DialogHeader>

        <Textarea
          autoFocus
          rows={3}
          value={instruction}
          onChange={(e) => setInstruction(e.target.value)}
          placeholder="e.g. verify checkout handles an invalid credit card"
          className="resize-none"
          onKeyDown={(e) => {
            if ((e.metaKey || e.ctrlKey) && e.key === "Enter") void submit();
          }}
        />

        <div className="flex flex-wrap gap-1.5">
          {SUGGESTIONS.map((s) => (
            <button
              key={s}
              type="button"
              onClick={() => setInstruction(s)}
              className="text-charcoal-400 hover:text-foreground rounded-full bg-white/5 px-2.5 py-1 text-[11px] transition-colors hover:bg-white/10"
            >
              {s}
            </button>
          ))}
        </div>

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
