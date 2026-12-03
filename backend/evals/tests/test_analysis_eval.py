"""LIVE failure-analyzer + reporter eval (Haiku). Opt-in:  pytest -m "llm and not judge" evals/tests/test_analysis_eval.py
Same regression semantics as the planner eval."""

import pytest

from evals.loaders import load_analysis_cases
from evals.tests.conftest import gap_param
from evals.tests.llm_fixtures import (
    analysis_results, assert_all_runs_pass, fail_on_infrastructure_error, mark_if_failing_in_baseline, report_results,
)

pytestmark = pytest.mark.llm
CASES = load_analysis_cases()


@pytest.mark.parametrize("case", [gap_param(c, strict=False) for c in CASES])
def test_analysis_case(case, request):
    res = analysis_results()[case.id]
    fail_on_infrastructure_error(res)
    mark_if_failing_in_baseline(request, "analysis", case.id)
    assert_all_runs_pass(res)


@pytest.mark.parametrize("case", [gap_param(c, strict=False) for c in CASES if c.golden_analysis is not None])
def test_report_case(case, request):
    res = report_results()[case.id]
    fail_on_infrastructure_error(res)
    mark_if_failing_in_baseline(request, "report", case.id)
    assert_all_runs_pass(res)
