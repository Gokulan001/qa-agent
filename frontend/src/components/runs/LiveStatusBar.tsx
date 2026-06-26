"use client";

import { useEffect, useRef, useState } from "react";
import { AnimatePresence, motion } from "framer-motion";
import { CheckCircle2, ChevronDown, Circle, Loader2 } from "lucide-react";
import type { RunStreamState } from "@/lib/query/useRunStream";

const PIPELINE: { key: string; label: string }[] = [
  { key: "planner",          label: "Plan"     },
  { key: "executor",         label: "Execute"  },
  { key: "validator",        label: "Validate" },
  { key: "failure_analyzer", label: "Analyse"  },
  { key: "reporter",         label: "Report"   },
];

function NodePipeline({
  currentNode,
  completedNodes,
}: {
  currentNode: string | null;
  completedNodes: string[];
}) {
  return (
    <div className="flex items-center gap-0 w-full">
      {PIPELINE.map((n, i) => {
        const done    = completedNodes.includes(n.key);
        const active  = currentNode === n.key;
        const pending = !done && !active;

        return (
          <div key={n.key} className="flex items-center flex-1 min-w-0">
            <div className="flex flex-col items-center gap-1 shrink-0">
              {done ? (
                <CheckCircle2 className="size-4 text-amber-400" />
              ) : active ? (
                <span className="relative flex size-4 items-center justify-center">
                  <span className="absolute inline-flex size-full animate-ping rounded-full bg-amber-400 opacity-50" />
                  <Loader2 className="size-4 text-amber-400 animate-spin relative" />
                </span>
              ) : (
                <Circle className="size-4 text-white/20" />
              )}
              <span
                className={`text-[10px] font-mono transition-colors ${
                  done
                    ? "text-amber-400"
                    : active
                    ? "text-amber-300 font-semibold"
                    : "text-white/25"
                }`}
              >
                {n.label}
              </span>
            </div>

            {/* connector line between nodes */}
            {i < PIPELINE.length - 1 ? (
              <div
                className={`h-px flex-1 mx-1 transition-colors ${
                  done ? "bg-amber-400/50" : "bg-white/10"
                }`}
              />
            ) : null}
          </div>
        );
      })}
    </div>
  );
}

function ThinkingPanel({
  text,
  node,
  active,
}: {
  text: string;
  node: string | null;
  active: boolean;
}) {
  const bottomRef = useRef<HTMLDivElement>(null);
  const [manualCollapsed, setManualCollapsed] = useState(false);
  // Expanded while streaming; user can toggle after node finishes
  const collapsed = !active && manualCollapsed;

  useEffect(() => {
    if (active) bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [text, active]);

  if (!text) return null;

  const NODE_LABELS: Record<string, string> = {
    planner:          "Planner thinking",
    failure_analyzer: "Analyser thinking",
    reporter:         "Reporter thinking",
  };
  const label = node ? (NODE_LABELS[node] ?? "AI thinking") : "AI thinking";

  return (
    <motion.div
      initial={{ opacity: 0, height: 0 }}
      animate={{ opacity: 1, height: "auto" }}
      exit={{ opacity: 0, height: 0 }}
      className="overflow-hidden"
    >
      <div className="rounded-lg border border-amber-500/15 bg-black/40 mt-1">
        {/* header — always visible */}
        <button
          onClick={() => setManualCollapsed((v: boolean) => !v)}
          className="flex w-full items-center justify-between px-3 py-2"
        >
          <p className="text-[10px] text-amber-500/60 font-mono uppercase tracking-widest">
            {label}
            {active ? (
              <span className="ml-2 inline-block w-1 h-2.5 bg-amber-400 animate-pulse align-middle" />
            ) : null}
          </p>
          <ChevronDown
            className={`text-amber-500/40 size-3 transition-transform duration-200 ${collapsed ? "" : "rotate-180"}`}
          />
        </button>

        {/* body — expands full while active, collapses after */}
        {!collapsed ? (
          <div
            className={`overflow-y-auto px-3 pb-3 transition-all duration-300 ${
              active ? "max-h-[55vh]" : "max-h-28"
            }`}
          >
            <p className="text-amber-300/80 font-mono text-xs leading-relaxed whitespace-pre-wrap">
              {text}
            </p>
            <div ref={bottomRef} />
          </div>
        ) : null}
      </div>
    </motion.div>
  );
}

const LLM_NODES = new Set(["planner", "failure_analyzer", "reporter"]);

export function LiveStatusBar({ stream }: { stream: RunStreamState }) {
  const { currentNode, completedNodes, currentStep, currentAction, totalSteps, thinkingText } = stream;
  const visible = currentNode !== null || completedNodes.length > 0;
  const thinkingActive = currentNode !== null && LLM_NODES.has(currentNode);

  const progressPct =
    currentStep !== null && totalSteps
      ? Math.round((currentStep / totalSteps) * 100)
      : null;

  return (
    <AnimatePresence initial={false}>
      {visible ? (
        <motion.div
          key="live-status"
          initial={{ opacity: 0, y: -6 }}
          animate={{ opacity: 1, y: 0 }}
          exit={{ opacity: 0, y: -6 }}
          transition={{ duration: 0.25, ease: "easeOut" }}
          className="w-full rounded-xl border border-white/10 bg-white/[0.03] p-4 space-y-4"
        >
          {/* Node pipeline */}
          <NodePipeline currentNode={currentNode} completedNodes={completedNodes} />

          {/* Progress bar — only during executor */}
          {currentNode === "executor" && progressPct !== null ? (
            <div className="space-y-1">
              <div className="flex justify-between items-center">
                <span className="text-charcoal-400 font-mono text-[11px]">
                  {currentAction?.replace(/_/g, " ") ?? ""}
                </span>
                <span className="text-charcoal-500 font-mono text-[11px] tabular-nums">
                  {currentStep} / {totalSteps}
                </span>
              </div>
              <div className="h-1.5 w-full rounded-full bg-white/10 overflow-hidden">
                <motion.div
                  className="h-full rounded-full bg-gradient-to-r from-amber-500 to-amber-400"
                  initial={{ width: 0 }}
                  animate={{ width: `${progressPct}%` }}
                  transition={{ duration: 0.4, ease: "easeOut" }}
                />
              </div>
            </div>
          ) : null}

          {/* Thinking panel */}
          <AnimatePresence>
            {thinkingText ? (
              <ThinkingPanel text={thinkingText} node={currentNode} active={thinkingActive} />
            ) : null}
          </AnimatePresence>
        </motion.div>
      ) : null}
    </AnimatePresence>
  );
}
