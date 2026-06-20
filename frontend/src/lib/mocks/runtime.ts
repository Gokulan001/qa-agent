// In-memory lifecycle for runs started via the mock New Run button.
// A session run transitions RUNNING -> COMPLETED over a few seconds, so the
// dashboard demonstrates a real-feeling run (poll-driven) without a backend.
import type { RunDetail, RunSummary } from "@/types/api";

interface SessionRun {
  runId: string;
  instruction: string;
  startedAtMs: number;
}

const STEP1_DONE = 3_000;
const RUN_MS = 6_000;

const sessionRuns: SessionRun[] = [];
let counter = 0;

function capitalize(s: string): string {
  const t = s.trim();
  return t ? t[0].toUpperCase() + t.slice(1) : "New run";
}

export function createSessionRun(instruction: string): string {
  counter += 1;
  const runId = `run_live${String(counter).padStart(6, "0")}`;
  sessionRuns.push({ runId, instruction, startedAtMs: Date.now() });
  return runId;
}

export function findSessionRun(id: string): SessionRun | undefined {
  return sessionRuns.find((r) => r.runId === id);
}

const elapsed = (r: SessionRun) => Date.now() - r.startedAtMs;
const isDone = (r: SessionRun) => elapsed(r) >= RUN_MS;

function toSummary(r: SessionRun): RunSummary {
  const done = isDone(r);
  return {
    run_id: r.runId,
    test_name: capitalize(r.instruction),
    user_instruction: r.instruction,
    execution_status: done ? "COMPLETED" : "RUNNING",
    review_status: "NOT_REQUIRED",
    recovered: false,
    recovery_count: 0,
    severity: null,
    jira_issue_key: null,
    started_at: new Date(r.startedAtMs).toISOString(),
    completed_at: done ? new Date(r.startedAtMs + RUN_MS).toISOString() : null,
    duration_ms: done ? RUN_MS : null,
  };
}

/** Newest session run first. */
export function getSessionSummaries(): RunSummary[] {
  return sessionRuns.map(toSummary).reverse();
}

export function getSessionDetail(r: SessionRun): RunDetail {
  const e = elapsed(r);
  const startedAt = new Date(r.startedAtMs).toISOString();
  const at = (ms: number) => new Date(r.startedAtMs + ms).toISOString();

  const step1Done = e >= STEP1_DONE;
  const runDone = isDone(r);

  const stepResults: RunDetail["step_results"] = [
    {
      step_id: "step_001",
      action_name: "login",
      execution_status: step1Done ? "COMPLETED" : "RUNNING",
      execution_message: step1Done ? "Action executed successfully" : null,
      executed_assertions: step1Done ? ["logout_button_visible"] : [],
      passed_assertion_keys: step1Done ? ["logout_button_visible"] : [],
      failed_assertions: [],
      screenshots: [],
      started_at: at(500),
      completed_at: step1Done ? at(STEP1_DONE) : at(500),
    },
  ];

  if (step1Done) {
    stepResults.push({
      step_id: "step_002",
      action_name: "navigate_to_menu",
      execution_status: runDone ? "COMPLETED" : "RUNNING",
      execution_message: runDone ? "Action executed successfully" : null,
      executed_assertions: runDone ? ["menu_categories_visible"] : [],
      passed_assertion_keys: runDone ? ["menu_categories_visible"] : [],
      failed_assertions: [],
      screenshots: [],
      started_at: at(STEP1_DONE),
      completed_at: runDone ? at(RUN_MS) : at(STEP1_DONE),
    });
  }

  return {
    summary: toSummary(r),
    execution_plan: {
      plan_id: `plan_${r.runId}`,
      test_goal: capitalize(r.instruction),
      planned_steps: [
        {
          step_id: "step_001",
          sequence_number: 1,
          action_name: "login",
          action_description: "Login with valid credentials",
          parameters: [{ key: "account_type", value: "valid" }],
          expected_result: "User is logged in",
        },
        {
          step_id: "step_002",
          sequence_number: 2,
          action_name: "navigate_to_menu",
          action_description: "Navigate to the menu",
          parameters: [],
          expected_result: "Menu renders",
        },
      ],
      flow_template_keys: ["login_valid"],
      created_at: startedAt,
    },
    step_results: stepResults,
    evidence: { screenshots: [], console_logs: [], network_logs: [], trace: null, video: null },
    failure_analysis: null,
    qa_report: null,
    review_decision: null,
  };
}
