"""Suite engine shared by the CLI (run_evals.py) and the pytest live tests: one code path, one set of numbers.

ERROR ACCOUNTING (pinned by tests/test_engine.py):
  * An infrastructure/scorer exception is an ERROR run - never a model pass or a model failure.
  * Error runs are excluded from every denominator and counted; a case whose runs ALL errored has status "error".
  * One bad case never aborts the suite. The CLI exits non-zero on errors and refuses to write a baseline.

CONCURRENCY / RATE LIMITS: default 2 workers (~9 s per call) stays far below the proxy's 100k tokens/min; if a 429 still happens
it is retried by HTTP status (not by string match) with a bounded sleep, and an exhausted retry becomes an ERROR run.
"""

import re
import time
import traceback
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from typing import Callable

from evals.runners import run_analysis, run_planner, run_report
from evals.schemas import AnalysisCase, PlannerCase
from evals.scorers.analysis import ANALYSIS_FIELDS, REPORT_FIELDS, score_analysis, score_report
from evals.scorers.common import Score
from evals.scorers.planner import score_planner

MAX_SLEEP_S = 60.0
RETRIES = 3
_RESET_RE = re.compile(r"resets at: (\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}) UTC")


def is_retryable(exc: BaseException) -> bool:
    """Rate-limit / overload only, by HTTP status or SDK error text - never a bare '429' substring."""
    if getattr(exc, "status_code", None) in (429, 529) or type(exc).__name__ in ("RateLimitError", "OverloadedError"):
        return True
    return any(m in str(exc) for m in ("Error code: 429", "Error code: 529", "overloaded_error", "Rate limit exceeded"))


def with_retry(fn: Callable, *args):
    for attempt in range(RETRIES + 1):
        try:
            return fn(*args)
        except Exception as exc:  # noqa: BLE001
            if not is_retryable(exc) or attempt == RETRIES:
                raise
            m = _RESET_RE.search(str(exc))
            wait = 20.0 * (attempt + 1)
            if m:
                reset = datetime.strptime(m.group(1), "%Y-%m-%d %H:%M:%S").replace(tzinfo=timezone.utc)
                wait = max(1.0, (reset - datetime.now(timezone.utc)).total_seconds() + 1.0)
            time.sleep(min(wait, MAX_SLEEP_S))


@dataclass
class RunOutcome:
    passed: bool
    failed_checks: list[str] = field(default_factory=list)
    details: list[str] = field(default_factory=list)
    error: str | None = None  # infrastructure / scorer exception: NOT a model result
    metrics: dict[str, float] = field(default_factory=dict)
    output: dict = field(default_factory=dict)  # snapshot, so results can be re-scored offline
    judge: dict | None = None
    latency_s: float = 0.0

    @property
    def is_error(self) -> bool:
        return self.error is not None


def error_outcome(exc: BaseException, latency: float = 0.0) -> RunOutcome:
    return RunOutcome(False, [], [f"{type(exc).__name__}: {exc}"], error=traceback.format_exc(limit=3), latency_s=round(latency, 2))


@dataclass
class CaseResult:
    case_id: str
    node: str
    tags: list[str]
    known_gap: str | None
    runs: list[RunOutcome]

    @property
    def valid_runs(self) -> list[RunOutcome]:
        return [r for r in self.runs if not r.is_error]

    @property
    def status(self) -> str:
        v = self.valid_runs
        if not v:
            return "error"
        n = sum(r.passed for r in v)
        return "pass" if n == len(v) else ("fail" if n == 0 else "flaky")

    def to_dict(self) -> dict:
        return {**asdict(self), "status": self.status}


def _from_score(score: Score, output: dict, latency: float) -> RunOutcome:
    return RunOutcome(score.passed, score.failed_checks(), score.details, metrics=score.metrics, output=output, latency_s=round(latency, 2))


def _judge(prompt: str, fields: dict[str, str]) -> dict:
    from evals.scorers.judge import judge
    try:
        v = with_retry(judge, prompt, fields)
        return {"faithful": v.faithful, "claims": v.claims}
    except Exception as exc:  # noqa: BLE001 - recorded AND counted (summarize -> judge_errors)
        return {"error": f"{type(exc).__name__}: {exc}"}


def _once(case, call: Callable, to_output: Callable, scorer: Callable, judge_fields: tuple | None, with_judge: bool) -> RunOutcome:
    t = time.time()
    try:
        result = with_retry(call, case)
        plan_or_report, prompt = result if isinstance(result, tuple) else (result, None)
        res = _from_score(scorer(case, plan_or_report, prompt) if prompt is not None else scorer(case, plan_or_report),
                          to_output(plan_or_report), time.time() - t)
        if with_judge and judge_fields:
            res.judge = _judge(prompt, {f: res.output[f] for f in judge_fields})
        return res
    except Exception as exc:  # noqa: BLE001 - one bad case must never abort the suite
        return error_outcome(exc, time.time() - t)


def _planner_out(plan) -> dict:
    return {"steps": [{"action": s.action_name, "params": {p.key: p.value for p in s.parameters}} for s in plan.planned_steps],
            "flow_template_keys": plan.flow_template_keys, "test_goal": plan.test_goal}


def _analysis_out(r) -> dict:
    return {**{f: str(getattr(r, f)) for f in ANALYSIS_FIELDS}, "failure_category": r.failure_category.value, "failed_step_id": r.failed_step_id}


def _run_suite(node: str, cases: list, once: Callable, runs: int, workers: int) -> list[CaseResult]:
    if runs < 1:
        raise ValueError("runs must be >= 1")
    jobs = [c for c in cases for _ in range(runs)]
    with ThreadPoolExecutor(max_workers=max(1, workers)) as pool:
        outcomes = list(pool.map(once, jobs))
    return [CaseResult(c.id, node, c.tags, c.known_gap, outcomes[i * runs:(i + 1) * runs]) for i, c in enumerate(cases)]


def run_planner_suite(cases: list[PlannerCase], runs: int = 1, workers: int = 2) -> list[CaseResult]:
    return _run_suite("planner", cases, lambda c: _once(c, run_planner, _planner_out, score_planner, None, False), runs, workers)


def run_analysis_suite(cases: list[AnalysisCase], runs: int = 1, workers: int = 2, with_judge: bool = False) -> list[CaseResult]:
    return _run_suite("analysis", cases, lambda c: _once(c, run_analysis, _analysis_out, score_analysis, ANALYSIS_FIELDS, with_judge), runs, workers)


def run_report_suite(cases: list[AnalysisCase], runs: int = 1, workers: int = 2, with_judge: bool = False) -> list[CaseResult]:
    cases = [c for c in cases if c.golden_analysis is not None]
    to_out = lambda r: {f: str(getattr(r, f)) for f in REPORT_FIELDS}  # noqa: E731
    return _run_suite("report", cases, lambda c: _once(c, run_report, to_out, score_report, REPORT_FIELDS, with_judge), runs, workers)


# ---------------------------------------------------------------------------
# Aggregation
# ---------------------------------------------------------------------------

def _mean(values: list[float]) -> float | None:
    return round(sum(values) / len(values), 4) if values else None


def summarize(results: list[CaseResult]) -> dict:
    """Headlines exclude known_gap cases (reported separately) and ERROR runs (counted, never scored)."""
    scored = [r for r in results if not r.known_gap and r.status != "error"]
    gaps = [r for r in results if r.known_gap and r.status != "error"]
    all_runs = [run for r in results for run in r.runs]

    def pass_rate(rs: list[CaseResult], ignore: str | None = None) -> float | None:
        def ok(run: RunOutcome) -> bool:
            return run.passed or bool(ignore and run.failed_checks and set(run.failed_checks) <= {ignore})

        per_case = [_mean([float(ok(run)) for run in r.valid_runs]) for r in rs]
        return _mean(per_case)

    by_cat: dict[str, list[CaseResult]] = {}
    for r in scored:
        for t in r.tags:
            if t.startswith("category:"):
                by_cat.setdefault(t, []).append(r)
    checks: dict[str, int] = {}
    for r in scored:
        for run in r.valid_runs:
            for c in run.failed_checks:
                checks[c] = checks.get(c, 0) + 1

    def metric(key: str) -> float | None:
        return _mean([run.metrics[key] for r in scored for run in r.valid_runs if key in run.metrics])

    judged = [run.judge for r in scored for run in r.valid_runs if run.judge is not None]
    judged_ok = [j for j in judged if "error" not in j]
    return {
        "n_cases": len(results), "n_scored": len(scored), "n_known_gap": len(gaps),
        "n_error_runs": sum(run.is_error for run in all_runs), "n_error_cases": sum(r.status == "error" for r in results),
        "pass_rate": pass_rate(scored),
        # analyzer only: the same runs with the failure_category check ignored
        "pass_rate_excl_category": pass_rate(scored, ignore="failure_category"),
        "known_gap_pass_rate": pass_rate(gaps),
        "by_category": {k: {"n": len(v), "pass_rate": pass_rate(v)} for k, v in sorted(by_cat.items())},
        "failed_check_counts": dict(sorted(checks.items(), key=lambda kv: -kv[1])),
        "mean_latency_s": _mean([run.latency_s for run in all_runs if not run.is_error]),
        "step_attribution_rate": metric("step_attributed"), "step_abstention_rate": metric("step_abstained"),
        "speculation_hits_per_run": metric("speculation_hits"),
        "judge_unfaithful_rate": _mean([float(not j["faithful"]) for j in judged_ok]), "judge_errors": len(judged) - len(judged_ok),
    }
