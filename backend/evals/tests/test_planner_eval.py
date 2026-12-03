"""LIVE planner eval (Haiku). Opt-in:  pytest -m llm evals/tests/test_planner_eval.py

Green on the current model, red on a REGRESSION: a case that fails in baseline.json is an expected failure; a case that passed
there and now fails is a real failure. A missing baseline FAILS (never skips)."""

import pytest

from evals.loaders import load_planner_cases
from evals.tests.conftest import gap_param
from evals.tests.llm_fixtures import assert_all_runs_pass, fail_on_infrastructure_error, mark_if_failing_in_baseline, planner_results

pytestmark = pytest.mark.llm


@pytest.mark.parametrize("case", [gap_param(c, strict=False) for c in load_planner_cases()])
def test_planner_case(case, request):
    res = planner_results()[case.id]
    fail_on_infrastructure_error(res)
    mark_if_failing_in_baseline(request, "planner", case.id)
    assert_all_runs_pass(res)
