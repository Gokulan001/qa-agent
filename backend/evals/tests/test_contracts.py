"""Cross-registry contract tests. No dataset, no LLM, no browser.

These catch the class of bug where two hand-maintained registries drift apart
(planner registry vs executor registry vs validation profiles vs flow templates).
A contract that currently fails is recorded as a strict xfail with the evidence.
"""

import ast
import asyncio
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace

import pytest

from app.execution import assertion_engine
from app.execution.action_validation_profiles import (
    ACTION_OUTCOME_MAP, ACTION_VALIDATION_PROFILES, DUAL_OUTCOME_MAP,
)
from app.execution.element_locator_registry import DYNAMIC_LOCATOR_REGISTRY, ELEMENT_LOCATOR_REGISTRY
from app.models.enums import AssertionType
from app.models.schemas import AssertionSpec
from app.nodes.executor import ACTION_REGISTRY
from app.nodes.planner import FLOW_ASSERTION_TEMPLATES, load_supported_actions, load_supported_assertions

PLANNER_ACTIONS = load_supported_actions()

# Actions with NO post-step validation in the default (no flow key) case. Pinned in BOTH directions so a new
# unvalidated action, or a fix that adds a profile, forces a conscious update here.
KNOWN_UNVALIDATED_BY_DEFAULT = {
    "quick_add_item": "GAP: ends on /cart like add_item_to_cart but has no profile (dataset row vp_quick_add_item_default)",
    "customize_and_add_item": "BY DESIGN: add-only; its docstring says view_cart owns cart-page verification",
    "fill_checkout_address": "GAP: validated only via flow keys the planner cannot emit (see the dual-key contract)",
    "update_profile_address": "GAP: validated only via flow keys the planner cannot emit (see the dual-key contract)",
}


def test_planner_and_executor_registries_match():
    assert set(PLANNER_ACTIONS) == set(ACTION_REGISTRY), (
        f"only in planner: {set(PLANNER_ACTIONS) - set(ACTION_REGISTRY)}; "
        f"only in executor: {set(ACTION_REGISTRY) - set(PLANNER_ACTIONS)}")


def test_unvalidated_actions_are_exactly_the_known_set():
    unvalidated = {a for a in PLANNER_ACTIONS if a not in ACTION_OUTCOME_MAP}
    assert unvalidated == set(KNOWN_UNVALIDATED_BY_DEFAULT), (
        f"newly unvalidated: {unvalidated - set(KNOWN_UNVALIDATED_BY_DEFAULT)}; "
        f"now validated (update the known set): {set(KNOWN_UNVALIDATED_BY_DEFAULT) - unvalidated}")


def test_executor_registry_maps_each_name_to_its_own_function():
    """Key-set equality is not enough: a swapped entry ("view_cart": view_profile_action) would pass it."""
    wrong = {n: fn.__name__ for n, fn in ACTION_REGISTRY.items() if fn.__name__ != f"{n}_action"}
    assert not wrong, f"executor registry entries wired to the wrong function: {wrong}"


def test_every_validation_profile_has_assertions():
    empty = [k for k, v in ACTION_VALIDATION_PROFILES.items() if not v["assertions"]]
    assert not empty, f"profiles with no assertions (the step would be silently unvalidated): {empty}"


def test_outcome_maps_point_at_existing_profiles():
    missing = {v for v in ACTION_OUTCOME_MAP.values()} | {v for v in DUAL_OUTCOME_MAP.values()}
    missing -= set(ACTION_VALIDATION_PROFILES)
    assert not missing, f"outcome keys without a profile: {missing}"


def test_flow_templates_reference_known_assertions():
    known = set(load_supported_assertions())
    bad = {(t, a) for t, keys in FLOW_ASSERTION_TEMPLATES.items() for a in keys if a not in known}
    assert not bad, f"flow templates reference unknown assertion keys (silently skipped at runtime): {bad}"


# Pairs known to be unreachable. A fix makes the strict xfail XPASS (suite RED) until this set is updated;
# a NEW unreachable pair fails outright because it is not listed.
KNOWN_UNREACHABLE_DUAL_KEYS = {
    ("fill_checkout_address", "checkout_valid"), ("fill_checkout_address", "checkout_invalid"),
    ("update_profile_address", "profile_address_valid"), ("update_profile_address", "profile_address_invalid"),
}


@pytest.mark.parametrize("action,flow_key", sorted(DUAL_OUTCOME_MAP), ids=lambda x: str(x))
def test_dual_outcome_flow_keys_are_selectable_by_planner(action, flow_key, request):
    """The planner can only choose keys from FLOW_ASSERTION_TEMPLATES. A DUAL_OUTCOME_MAP key
    outside that set can never be selected, so that profile is unreachable."""
    if (action, flow_key) in KNOWN_UNREACHABLE_DUAL_KEYS:
        request.applymarker(pytest.mark.xfail(strict=True, raises=AssertionError, reason=(
            f"KNOWN GAP: ({action!r}, {flow_key!r}) unreachable - {flow_key!r} not in FLOW_ASSERTION_TEMPLATES")))
    assert flow_key in FLOW_ASSERTION_TEMPLATES


def test_profile_locators_exist_in_registries():
    problems = []
    for outcome, prof in ACTION_VALIDATION_PROFILES.items():
        for a in prof["assertions"]:
            t, lk, dynamic = a["assertion_type"], a["locator_key"], bool(a["parameter_keys"]) or a["assertion_type"] in (
                AssertionType.ELEMENT_NOT_VISIBLE, AssertionType.ELEMENT_TEXT_CONTAINS, AssertionType.ELEMENT_VALUE_EQUALS)
            if t == AssertionType.URL_CONTAINS:
                continue
            reg = DYNAMIC_LOCATOR_REGISTRY if dynamic else ELEMENT_LOCATOR_REGISTRY
            if lk not in reg:
                problems.append(f"{outcome}.{a['assertion_key']}: locator '{lk}' not in {'dynamic' if dynamic else 'static'} registry")
    assert not problems, "\n".join(problems)


def test_profile_param_keys_are_acceptable_action_params():
    """An assertion may only depend on parameters its action can actually receive."""
    reverse: dict[str, set[str]] = {}
    for action, outcome in ACTION_OUTCOME_MAP.items():
        reverse.setdefault(outcome, set()).add(action)
    for (action, _), outcome in DUAL_OUTCOME_MAP.items():
        reverse.setdefault(outcome, set()).add(action)
    problems = []
    for outcome, actions in reverse.items():
        for a in ACTION_VALIDATION_PROFILES[outcome]["assertions"]:
            for key in a["parameter_keys"]:
                for action in actions:
                    if key not in PLANNER_ACTIONS[action]["supported_parameters"]:
                        problems.append(f"{outcome}: assertion needs '{key}' but action '{action}' cannot receive it")
    assert not problems, "\n".join(problems)


@pytest.mark.xfail(strict=True, raises=AssertionError, reason=(
    "KNOWN GAP: planner is told to OMIT item_name when the user gives none, but the "
    "item_added_to_cart / item_detail_viewed assertions read item_name -> resolve_params yields None "
    "-> assertion engine compares against the literal string 'None' (false failure)."))
def test_missing_optional_param_does_not_become_literal_none(monkeypatch):
    seen = {}

    class _Expect:
        def __init__(self, loc): pass
        async def to_contain_text(self, value, ignore_case=False): seen["value"] = value

    monkeypatch.setattr(assertion_engine, "expect", _Expect)
    monkeypatch.setitem(DYNAMIC_LOCATOR_REGISTRY, "cart_item_name", lambda page, params: object())
    spec = AssertionSpec(assertion_key="cart_item_name_match", assertion_type=AssertionType.ELEMENT_TEXT_CONTAINS,
                         locator_key="cart_item_name", parameter_keys=["item_name"])
    asyncio.run(assertion_engine.evaluate_assertion(SimpleNamespace(url="http://x/cart"), spec, step_parameters=[]))
    assert seen.get("value") not in ("None", None), f"asserted against {seen.get('value')!r}"


# ---------------------------------------------------------------------------
# Prompt <-> executor contract: "omit optional params" vs actions that require them
# ---------------------------------------------------------------------------
import re

from evals.scorers.planner import REQUIRED_PARAMS

from app.nodes.planner import PLANNER_SYSTEM_PROMPT


def _prompt_optional_params() -> set[str]:
    m = re.search(r"optional parameters \(([^)]*)\)", PLANNER_SYSTEM_PROMPT)
    assert m, "planner prompt no longer states which params are optional; update this contract"
    return {p.strip() for p in m.group(1).split(",")}


def _hard_required_params() -> dict[str, set[str]]:
    """Static scan of app/actions/flavorjet.py: params an action guards with `raise ValueError("Missing required parameter: X")`."""
    src = Path(__file__).parents[2] / "app" / "actions" / "flavorjet.py"
    out: dict[str, set[str]] = {}
    for fn in ast.walk(ast.parse(src.read_text())):
        if isinstance(fn, ast.AsyncFunctionDef) and fn.name.endswith("_action"):
            for node in ast.walk(fn):
                if (isinstance(node, ast.Raise) and isinstance(node.exc, ast.Call) and getattr(node.exc.func, "id", "") == "ValueError"
                        and node.exc.args and isinstance(node.exc.args[0], ast.Constant)):
                    m = re.search(r"Missing required parameter: (\w+)", str(node.exc.args[0].value))
                    if m:
                        out.setdefault(fn.name.removesuffix("_action"), set()).add(m.group(1))
    return out


def test_hard_required_param_scan_finds_the_known_guards():
    assert "account_type" in _hard_required_params().get("login", set())  # guards the scan itself against going vacuous


def test_every_guarded_param_is_declared_in_REQUIRED_PARAMS():
    """A new `raise ValueError('Missing required parameter: ...')` in the app must be added to the scorer's REQUIRED_PARAMS."""
    undeclared = {(a, p) for a, ps in _hard_required_params().items() for p in ps if p not in REQUIRED_PARAMS.get(a, ())}
    assert not undeclared, f"app guards these params but REQUIRED_PARAMS does not list them: {sorted(undeclared)}"


def test_REQUIRED_PARAMS_entries_exist_in_the_planner_registry():
    bad = [(a, p) for a, ps in REQUIRED_PARAMS.items() for p in ps if p not in PLANNER_ACTIONS.get(a, {}).get("supported_parameters", {})]
    assert not bad, f"REQUIRED_PARAMS names unknown action/param: {bad}"


KNOWN_OPTIONAL_PARAM_CONFLICTS = [("browse_category", "category_name"), ("remove_cart_item", "item_name"),
                                  ("search_menu", "search_query"), ("update_cart_quantity", "item_name")]


def _optional_param_conflicts():
    optional = _prompt_optional_params()
    return sorted((a, p) for a, ps in REQUIRED_PARAMS.items() for p in ps if p in optional)


def test_known_optional_param_conflicts_are_exactly_these():
    """Pins the conflict set so a NEW conflict (or a fixed one) is noticed."""
    assert _optional_param_conflicts() == KNOWN_OPTIONAL_PARAM_CONFLICTS


@pytest.mark.xfail(strict=True, raises=AssertionError, reason=(
    f"KNOWN GAP: the planner prompt says to omit item_name/category_name/search_query when unspecified, but these actions "
    f"need them: {KNOWN_OPTIONAL_PARAM_CONFLICTS}. A prompt-compliant plan fails at runtime."))
def test_prompt_optional_params_are_not_required_by_any_action():
    assert not _optional_param_conflicts()


# ---------------------------------------------------------------------------
# Safety contract: the LLM must not be able to smuggle an unregistered action to the browser
# ---------------------------------------------------------------------------
from unittest.mock import MagicMock

from _pytest.outcomes import Failed
from pydantic import ValidationError

from app.models.schemas import PlannedActionStep
from app.nodes.executor import execute_action_step


def _step(action: str) -> PlannedActionStep:
    return PlannedActionStep(step_id="step_001", sequence_number=1, action_name=action,
                             action_description="x", parameters=[], expected_result="x")


@pytest.mark.xfail(strict=True, raises=Failed, reason=(
    "KNOWN GAP: README says Pydantic validates action names against the registry, but "
    "PlannedActionStep.action_name is a bare `str` - an invented action passes schema validation."))
def test_schema_rejects_unregistered_action_names():
    with pytest.raises(ValidationError):
        _step("drop_database")


@pytest.mark.xfail(strict=True, raises=KeyError, reason=(
    "KNOWN GAP: ACTION_REGISTRY[action_name] sits OUTSIDE execute_action_step's try-block, so an invented "
    "action raises KeyError out of the executor node (no step result, no evidence, no failure analysis; the "
    "run is marked FAILED by service.py's catch-all, and finalize_browser_session is skipped - the latter is "
    "from reading the code, not reproduced against a live browser)."))
def test_unregistered_action_fails_the_step_not_the_run():
    result, _ = asyncio.run(execute_action_step(page=MagicMock(), step=_step("drop_database")))
    assert result.execution_status.value == "FAILED"


# ---------------------------------------------------------------------------
# Routing contract: a crashed step must never produce a green run
# ---------------------------------------------------------------------------
from app.graph import determine_validation_outcome_route
from app.models.enums import ExecutionStatus
from app.models.schemas import StepVerificationResult
from app.nodes.validator import execution_validator_node


@pytest.mark.xfail(strict=True, raises=AssertionError, reason=(
    "KNOWN GAP (verified by running the real node + route): execution_validator_node only collects failed ASSERTIONS. A step that "
    "crashed (FAILED) and has no validation profile - quick_add_item, customize_and_add_item, fill_checkout_address, "
    "update_profile_address - yields validation PASSED and routes to success_report_generator: the agent reports a green run "
    "while its own step failed."))
def test_crashed_step_without_profile_fails_validation_and_routes_to_failure_analysis():
    t = datetime(2026, 1, 1)
    step = StepVerificationResult(step_id="step_002", action_name="quick_add_item", execution_status=ExecutionStatus.FAILED,
                                  execution_message="Locator.click: Timeout 10000ms exceeded", started_at=t, completed_at=t)
    state = {"run_id": "contract", "step_verification_results": [step]}
    state.update(execution_validator_node(state))
    state["execution_evidence_bundle"] = None
    assert state["validation_result"].validation_status == ExecutionStatus.FAILED
    assert determine_validation_outcome_route(state) == "failure_analysis"


# ---------------------------------------------------------------------------
# Empty-plan guard: an empty plan must fail loudly instead of ending as a green run
# ---------------------------------------------------------------------------
from app.nodes import executor as executor_module  # module import: pytest would try to collect `test_executor_node`


def test_empty_plan_is_refused_before_any_browser_starts():
    state = {"run_id": "contract", "active_execution_plan": SimpleNamespace(planned_steps=[])}
    with pytest.raises(ValueError, match="empty plan"):
        asyncio.run(executor_module.test_executor_node(state))


# ---------------------------------------------------------------------------
# Planner output validation: the prompt asks, this code enforces
# ---------------------------------------------------------------------------
from app.execution.plan_validator import PlanValidationError, find_plan_problems
from app.models.schemas import ActionParameter, TestExecutionPlan as Plan  # alias: pytest would try to collect a class named Test*
from app.nodes import planner as planner_module  # module import: pytest would try to collect `test_planner_node`


def _plan(*steps):
    """steps: (action, {param: value}) tuples."""
    return Plan(
        plan_id="p", test_goal="g", created_at=datetime(2026, 1, 1),
        planned_steps=[PlannedActionStep(step_id=f"step_{i:03d}", sequence_number=i, action_name=a, action_description="x",
                                         parameters=[ActionParameter(key=k, value=v) for k, v in params.items()], expected_result="x")
                       for i, (a, params) in enumerate(steps, 1)])


@pytest.mark.parametrize("steps, instruction, expected", [
    ([("add_item_to_cart", {"item_name": "Burger"})], "add a burger to the cart", []),
    ([], "apply a promo code", []),                                                        # an empty plan is valid here
    ([("apply_promo_code", {"promo_code": "SAVE20"})], "apply a promo code", ["not a supported action"]),
    ([("add_item_to_cart", {"item_name": "<UNKNOWN>"})], "add an item", ["placeholder"]),
    ([("select_tip", {"tip_amount": "25"})], "select a 25 percent tip", ["must be one of"]),
    ([("update_cart_quantity", {"item_name": "Burger", "quantity": 2.5})], "set quantity", ["whole number"]),
    ([("update_cart_quantity", {"item_name": "Burger", "quantity": "2.0"})], "set quantity", ["whole number"]),
    ([("update_cart_quantity", {"item_name": "Burger", "quantity": "3"})], "set quantity", []),
    ([("view_cart", {"colour": "red"})], "view the cart", ["not a supported parameter"]),
    ([("quick_add_item", {"item_name": "Burger"})], "add a burger to the cart", ["add_item_to_cart"]),
    ([("quick_add_item", {"item_name": "Burger"})], "quick add a burger from the menu", []),
])
def test_find_plan_problems(steps, instruction, expected):
    problems = find_plan_problems(_plan(*steps), PLANNER_ACTIONS, instruction)
    assert len(problems) == len(expected) and all(e in p for e, p in zip(expected, problems)), problems


class _FakeLLM:
    """Stands in for the chat model: returns the scripted plans in order and records every request."""

    def __init__(self, *plans):
        self.plans, self.calls = list(plans), []

    def with_structured_output(self, schema):
        return self

    def invoke(self, messages):
        self.calls.append(messages)
        return self.plans.pop(0)


def test_planner_makes_one_call_when_the_plan_is_valid(monkeypatch):
    good = _plan(("add_item_to_cart", {"item_name": "Burger"}))
    fake = _FakeLLM(good)
    monkeypatch.setattr(planner_module, "llm", fake)
    assert planner_module.generate_structured_execution_plan("prompt", "add a burger") is good
    assert len(fake.calls) == 1


def test_planner_sends_the_problem_back_once_and_accepts_the_corrected_plan(monkeypatch):
    bad, good = _plan(("apply_promo_code", {"promo_code": "SAVE20"})), _plan()
    fake = _FakeLLM(bad, good)
    monkeypatch.setattr(planner_module, "llm", fake)
    assert planner_module.generate_structured_execution_plan("prompt", "apply a promo code") is good
    assert len(fake.calls) == 2
    assert "not a supported action" in fake.calls[1][-1].content


def test_planner_stops_with_the_rejected_plan_when_the_correction_is_still_invalid(monkeypatch):
    first, second = _plan(("apply_promo_code", {})), _plan(("delete_account", {}))
    fake = _FakeLLM(first, second)
    monkeypatch.setattr(planner_module, "llm", fake)
    with pytest.raises(PlanValidationError) as raised:
        planner_module.generate_structured_execution_plan("prompt", "delete my account")
    assert raised.value.plan is second and len(fake.calls) == planner_module.MAX_PLAN_ATTEMPTS


def test_planner_node_passes_the_instruction_to_the_validator(monkeypatch):
    """Without the instruction, the quick_add_item rule would reject a legitimate "quick add" request."""
    quick = _plan(("quick_add_item", {"item_name": "Burger"}))
    fake = _FakeLLM(quick)
    monkeypatch.setattr(planner_module, "llm", fake)
    state = {"run_id": "contract", "user_instruction": "quick add a burger from the menu"}
    assert planner_module.test_planner_node(state)["active_execution_plan"].planned_steps[0].action_name == "quick_add_item"
    assert len(fake.calls) == 1


def test_eval_runner_scores_a_rejected_plan_instead_of_raising(monkeypatch):
    from evals.runners import run_planner
    bad = _plan(("delete_account", {}))
    monkeypatch.setattr(planner_module, "llm", _FakeLLM(bad, bad))
    got = run_planner(SimpleNamespace(instruction="delete my account", replan=None))
    assert [s.action_name for s in got.planned_steps] == ["delete_account"]
