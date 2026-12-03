"""CLI scorecard.

    cd backend
    ../venv/bin/python -m evals.run_evals --node all --judge --write-baseline

Exit codes: 0 ok | 1 any ERROR run or below --fail-under | 2 --write-baseline refused (errors present).
Full per-case outputs go to evals/results/latest.json (gitignored). `--write-baseline` writes headline numbers and a per-case
status map to evals/baseline.json; copy a clean run to evals/frozen/ so the baseline stays reproducible with `evals.rescore`.
"""

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

from evals.engine import CaseResult, run_analysis_suite, run_planner_suite, run_report_suite, summarize
from evals.loaders import load_analysis_cases, load_planner_cases

ROOT = Path(__file__).parent
RESULTS = ROOT / "results"
BASELINE = ROOT / "baseline.json"
MODEL_UNDER_TEST = "claude-haiku-4-5"
BASELINE_KEYS = ("n_scored", "n_known_gap", "pass_rate", "pass_rate_excl_category", "by_category", "step_attribution_rate",
                 "step_abstention_rate", "speculation_hits_per_run", "judge_unfaithful_rate")


def _pct(v) -> str:
    return "n/a" if v is None else f"{v:.1%}"


def print_node(name: str, results: list[CaseResult], s: dict, verbose: bool = True) -> None:
    print(f"\n=== {name.upper()}  ({s['n_scored']} scored + {s['n_known_gap']} known-gap cases) ===")
    if s["n_error_runs"]:
        print(f"!!! {s['n_error_runs']} ERROR runs in {s['n_error_cases']} cases (infrastructure/scorer, NOT model results; excluded)")
    print(f"pass rate: {_pct(s['pass_rate'])}", end="")
    if name == "analysis":
        print(f"   |   ignoring failure_category: {_pct(s['pass_rate_excl_category'])}", end="")
    print()
    if s["step_attribution_rate"] is not None:
        print(f"failed_step_id: correct {_pct(s['step_attribution_rate'])} | abstained {_pct(s['step_abstention_rate'])} | wrong = hard fail")
    if s["judge_unfaithful_rate"] is not None or s["judge_errors"]:
        print(f"judge (advisory): unfaithful {_pct(s['judge_unfaithful_rate'])}   judge errors: {s['judge_errors']}")
    for cat, v in s["by_category"].items():
        print(f"  {cat:<34} n={v['n']:<3} {_pct(v['pass_rate'])}")
    if s["failed_check_counts"]:
        print("  failed checks:", s["failed_check_counts"])
    if verbose:
        for r in (r for r in results if r.status not in ("pass",)):
            first = next((run for run in r.runs if run.is_error or not run.passed), r.runs[0])
            print(f"   [{'KNOWN_GAP' if r.known_gap else r.status.upper()}] {r.case_id}  {'; '.join(first.details)[:220]}")


def write_baseline(out: dict[str, list[CaseResult]], summaries: dict[str, dict], stamp: str, source: str) -> None:
    existing = json.loads(BASELINE.read_text()) if BASELINE.exists() else {"nodes": {}}
    existing.update({"timestamp": stamp, "model_under_test": MODEL_UNDER_TEST, "source": source})
    for n, s in summaries.items():
        existing["nodes"][n] = {k: s[k] for k in BASELINE_KEYS}
        existing["nodes"][n]["case_status"] = {r.case_id: r.status for r in out[n]}
    BASELINE.write_text(json.dumps(existing, indent=2))
    print(f"baseline written: {BASELINE}")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--node", choices=["planner", "analysis", "report", "all"], default="all")
    ap.add_argument("--runs", type=int, default=1, help="samples per case (temperature 0: extra samples rarely differ)")
    ap.add_argument("--workers", type=int, default=2)
    ap.add_argument("--judge", action="store_true", help="also run the advisory faithfulness judge (analysis/report)")
    ap.add_argument("--only", help="comma-separated case ids")
    ap.add_argument("--fail-under", type=float, help="exit 1 if any node's pass rate is below this (0-1)")
    ap.add_argument("--write-baseline", action="store_true")
    args = ap.parse_args(argv)
    if args.runs < 1:
        ap.error("--runs must be >= 1")
    if args.write_baseline and args.only:
        ap.error("--write-baseline with --only would drop every other case from the baseline; run the full suite")

    pcases, acases = load_planner_cases(), load_analysis_cases()
    if args.only:
        only = set(args.only.split(","))
        unknown = sorted(only - {c.id for c in pcases} - {c.id for c in acases})
        if unknown:
            ap.error(f"--only: unknown case ids {unknown}")
        pcases, acases = [c for c in pcases if c.id in only], [c for c in acases if c.id in only]

    out: dict[str, list[CaseResult]] = {}
    if args.node in ("planner", "all") and pcases:
        out["planner"] = run_planner_suite(pcases, args.runs, args.workers)
    if args.node in ("analysis", "all") and acases:
        out["analysis"] = run_analysis_suite(acases, args.runs, args.workers, args.judge)
    if args.node in ("report", "all") and any(c.golden_analysis for c in acases):
        out["report"] = run_report_suite(acases, args.runs, args.workers, args.judge)
    if not out:
        ap.error("nothing to run (check --node / --only)")

    summaries = {n: summarize(rs) for n, rs in out.items()}
    for n, rs in out.items():
        print_node(n, rs, summaries[n])

    RESULTS.mkdir(exist_ok=True)
    stamp = datetime.now(timezone.utc).isoformat(timespec="seconds")
    (RESULTS / "latest.json").write_text(json.dumps({"timestamp": stamp, "runs": args.runs, "summaries": summaries,
                                                     "cases": {n: [r.to_dict() for r in rs] for n, rs in out.items()}}, indent=2, default=str))
    print(f"\nfull results: {RESULTS / 'latest.json'}")

    errors = sum(s["n_error_runs"] + s["judge_errors"] for s in summaries.values())
    code = 1 if errors else 0
    if errors:
        print(f"FAIL: {errors} error runs / judge errors (not model results).", file=sys.stderr)
    if args.fail_under is not None:
        low = {n: s["pass_rate"] for n, s in summaries.items() if s["pass_rate"] is not None and s["pass_rate"] < args.fail_under}
        if low:
            print(f"FAIL: below --fail-under {args.fail_under}: {low}", file=sys.stderr)
            code = 1
    if args.write_baseline:
        if errors:
            print("REFUSING to write baseline: errors present (a polluted baseline would lower the gate).", file=sys.stderr)
            return 2
        write_baseline(out, summaries, stamp, "live run")
    return code


if __name__ == "__main__":
    sys.exit(main())
