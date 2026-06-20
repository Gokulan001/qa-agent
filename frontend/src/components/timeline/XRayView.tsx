"use client";

import { motion } from "framer-motion";

import { StepStatusPill } from "@/components/primitives/StatusPill";
import { cn } from "@/lib/utils";
import type { RunDetail } from "@/types/api";

function Layer({
  title,
  accent,
  index,
  children,
}: {
  title: string;
  accent: string;
  index: number;
  children: React.ReactNode;
}) {
  return (
    <motion.section
      initial={{ opacity: 0, y: 12 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ delay: index * 0.07, duration: 0.3 }}
      className="glass rounded-xl p-4"
    >
      <div className="mb-3 flex items-center gap-2">
        <span className={cn("size-2 rounded-full", accent)} />
        <h3 className="text-charcoal-400 font-mono text-[11px] uppercase tracking-wider">{title}</h3>
      </div>
      {children}
    </motion.section>
  );
}

function Row({ k, v }: { k: string; v: string }) {
  return (
    <div className="grid grid-cols-[7rem_1fr] gap-3 py-0.5 text-xs">
      <span className="text-charcoal-500 font-mono">{k}</span>
      <span className="text-charcoal-200">{v}</span>
    </div>
  );
}

export function XRayView({ detail }: { detail: RunDetail }) {
  let idx = 0;
  const recovery = detail.step_results.flatMap((s) => s.recovery_attempts ?? []);

  return (
    <div className="space-y-3">
      {detail.execution_plan ? (
        <Layer title="Planner · prompt → plan" accent="bg-brand-500" index={idx++}>
          <Row k="instruction" v={detail.summary.user_instruction} />
          <Row k="goal" v={detail.execution_plan.test_goal} />
          <pre className="text-charcoal-300 mt-2 overflow-x-auto rounded-lg bg-black/30 p-3 font-mono text-[11px] leading-relaxed">
            {detail.execution_plan.planned_steps
              .map(
                (p) =>
                  `${p.sequence_number}. ${p.action_name}(${p.parameters
                    .map((x) => `${x.key}=${x.value}`)
                    .join(", ")})`,
              )
              .join("\n")}
          </pre>
        </Layer>
      ) : null}

      <Layer title="Executor · actions" accent="bg-brand-400" index={idx++}>
        <div className="space-y-2">
          {detail.step_results.map((s) => (
            <div key={s.step_id} className="flex items-center gap-3 rounded-lg bg-white/[0.02] px-3 py-2">
              <span className="text-charcoal-200 font-mono text-xs">{s.action_name}</span>
              <span className="text-charcoal-500 truncate text-[11px]">{s.execution_message ?? "—"}</span>
              <StepStatusPill status={s.execution_status} className="ml-auto" />
            </div>
          ))}
        </div>
      </Layer>

      <Layer title="Validator · assertions" accent="bg-pass" index={idx++}>
        <div className="space-y-2">
          {detail.step_results.map((s) => (
            <div key={s.step_id} className="flex flex-wrap items-center gap-1.5">
              <span className="text-charcoal-500 mr-1 font-mono text-[10px]">{s.action_name}</span>
              {s.passed_assertion_keys.map((k) => (
                <span key={k} className="text-pass bg-pass/10 rounded px-1.5 py-0.5 font-mono text-[10px]">
                  ✓ {k}
                </span>
              ))}
              {s.failed_assertions.map((f) => (
                <span key={f.assertion_id} className="text-fail bg-fail/10 rounded px-1.5 py-0.5 font-mono text-[10px]">
                  ✗ {f.assertion_id}
                </span>
              ))}
              {s.passed_assertion_keys.length === 0 && s.failed_assertions.length === 0 ? (
                <span className="text-charcoal-600 text-[10px]">no assertions</span>
              ) : null}
            </div>
          ))}
        </div>
      </Layer>

      {recovery.length > 0 ? (
        <Layer title="Recovery · attempts" accent="bg-recovery" index={idx++}>
          <pre className="text-charcoal-300 overflow-x-auto rounded-lg bg-black/30 p-3 font-mono text-[11px] leading-relaxed">
            {recovery
              .map(
                (a) =>
                  `#${a.attempt_number} ${a.strategy_used} → ${a.success ? "OK" : "FAIL"} (${a.duration_ms}ms)`,
              )
              .join("\n")}
          </pre>
        </Layer>
      ) : null}

      {detail.failure_analysis ? (
        <Layer title="Analysis · root cause" accent="bg-fail" index={idx++}>
          <Row k="category" v={detail.failure_analysis.failure_category} />
          <Row k="root cause" v={detail.failure_analysis.root_cause_summary} />
          <Row k="technical" v={detail.failure_analysis.technical_explanation} />
          <Row k="impact" v={detail.failure_analysis.business_impact} />
          <Row k="next action" v={detail.failure_analysis.recommended_next_action} />
        </Layer>
      ) : null}

      {detail.qa_report ? (
        <Layer title="Reporter · QA report" accent="bg-violet-500" index={idx++}>
          <Row k="issue" v={detail.qa_report.issue_summary} />
          <Row k="expected" v={detail.qa_report.expected_behavior} />
          <Row k="actual" v={detail.qa_report.actual_behavior} />
          <Row k="fix" v={detail.qa_report.recommended_fix} />
        </Layer>
      ) : null}
    </div>
  );
}
