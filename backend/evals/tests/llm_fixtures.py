"""Shared helpers for the LIVE tests. Each suite runs ONCE per session (parallel); every per-case test reads the cache."""

import json
import os
from functools import lru_cache

import pytest

from evals.engine import CaseResult, run_analysis_suite, run_planner_suite, run_report_suite
from evals.loaders import load_analysis_cases, load_planner_cases
from evals.run_evals import BASELINE

RUNS = int(os.getenv("EVAL_RUNS", "1"))
WORKERS = int(os.getenv("EVAL_WORKERS", "2"))


@lru_cache(maxsize=1)
def baseline() -> dict | None:
    return json.loads(BASELINE.read_text()) if BASELINE.exists() else None


@lru_cache(maxsize=None)
def planner_results() -> dict[str, CaseResult]:
    return {r.case_id: r for r in run_planner_suite(load_planner_cases(), RUNS, WORKERS)}


@lru_cache(maxsize=None)
def analysis_results() -> dict[str, CaseResult]:
    return {r.case_id: r for r in run_analysis_suite(load_analysis_cases(), RUNS, WORKERS)}


@lru_cache(maxsize=None)
def report_results() -> dict[str, CaseResult]:
    return {r.case_id: r for r in run_report_suite(load_analysis_cases(), RUNS, WORKERS)}


def fail_on_infrastructure_error(res: CaseResult) -> None:
    """An ERROR run is not a model result: fail LOUDLY (pytest.fail is not swallowed by xfail(raises=AssertionError))."""
    err = next((r for r in res.runs if r.is_error), None)
    if err is not None:
        pytest.fail(f"INFRASTRUCTURE/SCORER ERROR on {res.case_id} (not a model result): {'; '.join(err.details)}", pytrace=False)


def mark_if_failing_in_baseline(request, node: str, case_id: str) -> None:
    """The regression rule: a case recorded as failing in baseline.json is an expected failure; a case that PASSED there and
    fails now is a real failure. A missing baseline FAILS (it must never silently disable the gate)."""
    b = baseline()
    if not b or node not in b.get("nodes", {}):
        pytest.fail(f"no baseline for {node}: run `python -m evals.run_evals --node {node} --write-baseline` (or `python -m evals.rescore "
                    f"--write-baseline`) and commit evals/baseline.json", pytrace=False)
    status = b["nodes"][node]["case_status"].get(case_id)
    if status is not None and status != "pass":
        request.applymarker(pytest.mark.xfail(strict=False, raises=AssertionError,
                                              reason=f"recorded as '{status}' in baseline.json (model behaviour). A REGRESSION is a case that passed there."))


def assert_all_runs_pass(res: CaseResult) -> None:
    bad = next((r for r in res.valid_runs if not r.passed), None)
    assert bad is None, f"{bad.failed_checks}: {'; '.join(bad.details)}\noutput={bad.output}"
