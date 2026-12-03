"""Re-score SAVED model outputs offline with the CURRENT scorers + dataset labels. No LLM calls.

    ../venv/bin/python -m evals.rescore                      # evals/frozen/final_run.json (committed outputs)
    ../venv/bin/python -m evals.rescore path/to/latest.json --write-baseline

Adjudicating a label or a scoring rule must never cost API budget, and the headline numbers must be reproducible from files in
the repo: baseline.json = (frozen outputs, scorer code, dataset). Judge verdicts are carried over from the saved run when present.
"""

import argparse
import json
from datetime import datetime
from pathlib import Path

from app.models.enums import FailureCategory, SeverityLevel
from app.models.schemas import (
    ActionParameter, FailureAnalysisReport, PlannedActionStep, StructuredQAReport, TestExecutionPlan,
)
from evals.engine import CaseResult, RunOutcome, summarize
from evals.loaders import load_analysis_cases, load_planner_cases
from evals.run_evals import print_node, write_baseline
from evals.runners import analysis_prompt, report_prompt
from evals.scorers.analysis import score_analysis, score_report
from evals.scorers.planner import score_planner

FROZEN = Path(__file__).parent / "frozen" / "final_run.json"
_TS = datetime(2026, 1, 1)


def _outcome(score, run) -> RunOutcome:
    judge = run.get("judge")
    judge = judge if judge and ("faithful" in judge or "error" in judge) else None  # drop verdicts from the retired 1-5 rubric
    return RunOutcome(score.passed, score.failed_checks(), score.details, metrics=score.metrics, output=run["output"],
                      judge=judge, latency_s=run.get("latency_s", 0.0))


def rescore(node: str, saved: list[dict]) -> list[CaseResult]:
    known = {c.id: c for c in (load_planner_cases() if node == "planner" else load_analysis_cases())
             if node != "report" or c.golden_analysis is not None}
    out: list[CaseResult] = []
    for r in saved:
        if r["case_id"] not in known:  # dataset changed since the run: skip loudly, never KeyError
            print(f"[rescore] skipping {r['case_id']}: no longer in the dataset")
            continue
        c, runs = known[r["case_id"]], []
        for run in r["runs"]:
            o = run["output"]
            if not o:  # an errored run stays an error: never silently re-scored
                runs.append(RunOutcome(False, [], run["details"], error=run.get("error") or "errored in the saved run"))
            elif node == "planner":
                plan = TestExecutionPlan(
                    plan_id="x", test_goal=o["test_goal"], flow_template_keys=o["flow_template_keys"], created_at=_TS,
                    planned_steps=[PlannedActionStep(step_id=f"s{i}", sequence_number=i, action_name=s["action"], action_description="",
                                                     expected_result="", parameters=[ActionParameter(key=k, value=v) for k, v in s["params"].items()])
                                   for i, s in enumerate(o["steps"], 1)])
                runs.append(_outcome(score_planner(c, plan), run))
            elif node == "analysis":
                rep = FailureAnalysisReport(
                    analysis_id="x", severity_level=SeverityLevel.MEDIUM, generated_at=_TS, business_impact=o["business_impact"],
                    root_cause_summary=o["root_cause_summary"], technical_explanation=o["technical_explanation"],
                    probable_failure_reason=o["probable_failure_reason"], recommended_next_action=o["recommended_next_action"],
                    failure_category=FailureCategory(o["failure_category"]), failed_step_id=o["failed_step_id"])
                runs.append(_outcome(score_analysis(c, rep, analysis_prompt(c)), run))
            else:
                rep = StructuredQAReport(report_id="x", reproduction_steps=[], expected_behavior="", actual_behavior="", severity_level=SeverityLevel.MEDIUM,
                                         generated_at=_TS, issue_summary=o["issue_summary"], evidence_summary=o["evidence_summary"], recommended_fix=o["recommended_fix"])
                runs.append(_outcome(score_report(c, rep, report_prompt(c)), run))
        out.append(CaseResult(r["case_id"], node, c.tags, c.known_gap, runs))
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("results_json", nargs="?", default=str(FROZEN))
    ap.add_argument("--node", choices=["planner", "analysis", "report"])
    ap.add_argument("-q", "--quiet", action="store_true")
    ap.add_argument("--write-baseline", action="store_true", help="rebuild baseline.json from these saved outputs (no model calls)")
    args = ap.parse_args()
    saved = json.load(open(args.results_json))
    out, summaries = {}, {}
    for node, cases in saved["cases"].items():
        if args.node and node != args.node:
            continue
        out[node] = rescore(node, cases)
        summaries[node] = summarize(out[node])
        print_node(node, out[node], summaries[node], verbose=not args.quiet)
    if args.write_baseline:
        if any(s["n_error_runs"] for s in summaries.values()):
            raise SystemExit("REFUSING to write baseline: error runs present")
        write_baseline(out, summaries, saved["timestamp"], f"rescored from {Path(args.results_json).name} (live run {saved['timestamp']}) with the current scorers/labels")


if __name__ == "__main__":
    main()
