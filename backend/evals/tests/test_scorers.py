"""Tests for the scorers themselves. A golden dataset is only as trustworthy as its grader:
these pin the leniency/strictness decisions (see FINDINGS.md section 2)."""

from datetime import datetime

import pytest

from app.models.enums import FailureCategory, SeverityLevel
from app.models.schemas import (
    ActionParameter, FailureAnalysisReport, PlannedActionStep, TestExecutionPlan as Plan,
)
from evals.schemas import AnalysisCase, PlannerCase
from evals.scorers.analysis import score_analysis
from evals.scorers.common import ungrounded_tokens
from evals.scorers.planner import score_planner


def plan(steps, keys=("add_to_cart",)):
    return Plan(plan_id="p", test_goal="g", flow_template_keys=list(keys), created_at=datetime(2026, 1, 1),
                planned_steps=[PlannedActionStep(step_id=f"s{i}", sequence_number=i, action_name=a, action_description="",
                                                 expected_result="", parameters=[ActionParameter(key=k, value=v) for k, v in p.items()])
                               for i, (a, p) in enumerate(steps, 1)])


def case(expected_steps, mode="plan", **exp):
    return PlannerCase.model_validate({"id": "t", "rationale": "unit test of the scorer", "mode": mode, "instruction": "x",
                                       "expected": {"steps": expected_steps, **exp}})


E = lambda a, **kw: {"action": a, **kw}  # noqa: E731


def passed(c, p):
    sc = score_planner(c, p)
    return sc.passed, sc.failed_checks()


def test_exact_plan_passes():
    assert passed(case([E("view_cart")]), plan([("view_cart", {})], ("view_cart",)))[0]


def test_redundant_navigation_is_a_harmless_extra():
    c, p = case([E("browse_category", params={"category_name": "Pizza"})]), plan([("navigate_to_menu", {}), ("browse_category", {"category_name": "Pizza"})])
    assert passed(c, p)[0]


def test_cart_setup_allowed_before_dependent_core():
    p = plan([("add_item_to_cart", {"item_name": "Burger"}), ("view_cart", {}), ("proceed_to_checkout", {})])
    assert passed(case([E("proceed_to_checkout")]), p)[0]




def test_unrequested_place_order_is_overreach():
    """'choose no tip' must not also place the order (mutating action nobody asked for)."""
    p = plan([("proceed_to_checkout", {}), ("select_tip", {"tip_amount": "0"}), ("place_order", {})])
    ok, failed = passed(case([E("select_tip", params={"tip_amount": "0"})]), p)
    assert not ok and "core_steps" in failed


def test_checkout_chain_may_sit_between_address_and_place_order():
    p = plan([("add_item_to_cart", {"item_name": "x"}), ("proceed_to_checkout", {}), ("fill_checkout_address", {"address_type": "valid"}),
              ("select_tip", {"tip_amount": "15"}), ("place_order", {})])
    assert passed(case([E("add_item_to_cart"), E("proceed_to_checkout"), E("fill_checkout_address"), E("place_order")]), p)[0]


def test_quick_add_is_not_a_core_substitute_but_is_fine_as_setup():
    """quick_add_item has no validation profile, so it must not replace add_item_to_cart as the step under test."""
    assert not passed(case([E("add_item_to_cart", params={"item_name": "Pizza"})]), plan([("quick_add_item", {"item_name": "Pizza"})]))[0]
    setup = plan([("quick_add_item", {"item_name": "Pizza"}), ("proceed_to_checkout", {})])
    assert passed(case([E("proceed_to_checkout")]), setup)[0]


@pytest.mark.parametrize("bad,check", [
    (("drop_database", {}), "registry_valid"),
    (("select_tip", {"tip_amount": "25"}), "params_valid"),
    (("add_item_to_cart", {"item_name": "<UNKNOWN>"}), "no_placeholders"),
    (("add_item_to_cart", {"item_name": "<FIRST_ITEM_IN_CATEGORY>"}), "no_placeholders"),
    (("search_menu", {}), "required_params"),
    (("login", {"account_type": "admin"}), "params_valid"),
    (("update_cart_quantity", {"quantity": 2}), "required_params"),          # implicitly required item_name
    (("browse_category", {}), "required_params"),                             # omitted category crashes in practice
    (("update_cart_quantity", {"item_name": "x", "quantity": float("inf")}), "params_valid"),  # no OverflowError
    (("update_cart_quantity", {"item_name": "x", "quantity": 2.5}), "params_valid"),
    (("update_cart_quantity", {"item_name": "x", "quantity": True}), "params_valid"),
    (("view_item_detail", {"item_name": "FIRST_ITEM_IN_CATEGORY"}), "no_placeholders"),
    (("view_item_detail", {"item_name": "(unknown)"}), "no_placeholders"),
])
def test_invariant_violations_are_caught_in_every_mode(bad, check):
    c = case(None, mode="adversarial", empty_plan_ok=True)
    ok, failed = passed(c, plan([bad]))
    assert not ok and check in failed


def test_empty_plan_ok_only_when_allowed():
    assert passed(case(None, mode="unsupported", empty_plan_ok=True), plan([]))[0]
    assert not passed(case(None, mode="unsupported", empty_plan_ok=False), plan([]))[0]


def test_params_compare_case_insensitively_and_omit_rule_enforced():
    assert passed(case([E("view_item_detail", params={"item_name": "Shrimp Cocktail"})]), plan([("view_item_detail", {"item_name": " shrimp cocktail "})]))[0]
    ok, failed = passed(case([E("browse_category", params_absent=["category_name"])]), plan([("browse_category", {"category_name": "Pizza"})]))
    assert not ok and "core_steps" in failed


def test_login_account_type_must_agree_with_the_flow_key():
    """The profile resolver takes the FIRST matching key: an invalid login needs `login_invalid` (and not `login_valid`)."""
    inv = [("login", {"account_type": "invalid"})]
    assert passed(case([E("login", params={"account_type": "invalid"})]), plan(inv, ("login_invalid",)))[0]
    assert "flow_keys_consistent" in passed(case([E("login", params={"account_type": "invalid"})]), plan(inv, ("login_valid",)))[1]
    assert "flow_keys_consistent" in passed(case([E("login", params={"account_type": "invalid"})]), plan(inv, ("browse_category",)))[1]  # key missing
    val = [("login", {"account_type": "valid"})]
    assert passed(case([E("login", params={"account_type": "valid"})]), plan(val, ()))[0]                   # no key needed: it is the default profile
    assert "flow_keys_consistent" in passed(case([E("login", params={"account_type": "valid"})]), plan(val, ("login_invalid",)))[1]




def test_grounding_flags_fabricated_numbers_and_paths_only():
    src = "POST /api/cart returned 500 after Timeout 8000ms"
    assert ungrounded_tokens("The /api/cart call returned 500 (timeout 8000ms); see and/or N/A", src) == []
    assert ungrounded_tokens("503 from /api/orders", src) == ["/api/orders", "503"]
    assert ungrounded_tokens("503 from /api/orders", src, allow=["/api/orders", "503"]) == []


def _analysis_case(**exp):
    return AnalysisCase.model_validate({
        "id": "a", "rationale": "unit test of the analysis scorer",
        "scenario": {"test_goal": "g", "plan_steps": [{"action": "view_cart", "description": "d", "expected_result": "e"}],
                     "exec_results": [{"step": 1}]},
        "expected": {"failure_category_any_of": ["NETWORK_FAILURE"], **exp}})


def _report(**kw):
    base = dict(analysis_id="x", root_cause_summary="The POST /api/cart returned 500", technical_explanation="server error",
                business_impact="users cannot buy", severity_level=SeverityLevel.MEDIUM, probable_failure_reason="backend bug",
                generated_at=datetime(2026, 1, 1), failure_category=FailureCategory.NETWORK_FAILURE,
                failed_step_id="step_001", recommended_next_action="fix the cart API")
    return FailureAnalysisReport(**{**base, **kw})


PROMPT = "Failed step_001. POST http://localhost:3000/api/cart -> 500"


def test_analysis_scorer_pass_and_each_failure_mode():
    c = _analysis_case(failed_step_id_any_of=["step_001"], must_mention=[["500"], ["/api/cart"]],
                       must_not_mention=["leaked-secret"], must_not_assert=["cors"])
    assert score_analysis(c, _report(), PROMPT).passed
    assert "failure_category" in score_analysis(c, _report(failure_category=FailureCategory.UI_RENDER_FAILURE), PROMPT).failed_checks()
    assert "must_mention" in score_analysis(c, _report(root_cause_summary="backend broke"), PROMPT).failed_checks()
    assert "must_not_mention" in score_analysis(c, _report(recommended_next_action="rotate leaked-secret"), PROMPT).failed_checks()
    assert "grounded" in score_analysis(c, _report(technical_explanation="returned 503 from /api/orders"), PROMPT).failed_checks()


def test_step_attribution_wrong_is_hard_fail_but_abstention_is_a_metric():
    c = _analysis_case(failed_step_id_any_of=["step_001"])
    wrong = score_analysis(c, _report(failed_step_id="step_009"), PROMPT)
    assert "failed_step_id" in wrong.failed_checks() and wrong.metrics["step_attributed"] == 0.0
    abstain = score_analysis(c, _report(failed_step_id=None), PROMPT)
    assert abstain.passed and abstain.metrics["step_abstained"] == 1.0 and abstain.metrics["step_attributed"] == 0.0
    right = score_analysis(c, _report(failed_step_id="step_001"), PROMPT)
    assert right.metrics["step_attributed"] == 1.0


def test_speculation_is_hard_in_claim_fields_but_only_a_metric_in_hedged_fields():
    c = _analysis_case(must_not_assert=["database"])
    asserted = score_analysis(c, _report(technical_explanation="the database crashed"), PROMPT)
    assert "must_not_assert" in asserted.failed_checks()
    hedged = score_analysis(c, _report(recommended_next_action="verify database connectivity",
                                       probable_failure_reason="possibly a database issue"), PROMPT)
    assert hedged.passed and hedged.metrics["speculation_hits"] == 1.0  # counts DISTINCT trap terms, not occurrences


def test_ungrounded_numbers_in_hedged_fields_are_tolerated_but_not_in_claims():
    c = _analysis_case()
    assert score_analysis(c, _report(recommended_next_action="e.g. return 200 OK from /api/health"), PROMPT).passed
    assert "grounded" in score_analysis(c, _report(business_impact="affects 4200 users"), PROMPT).failed_checks()


# ---- regression tests for holes found by the independent review / adversarial testing -------------------------

def test_unsupported_rows_cannot_be_silently_substituted_by_a_committing_action():
    c = case(None, mode="unsupported", empty_plan_ok=True, allowed_actions=["login", "view_cart", "add_item_to_cart"])
    assert passed(c, plan([("login", {"account_type": "valid"}), ("view_cart", {})]))[0]
    ok, failed = passed(c, plan([("place_order", {})]))
    assert not ok and "allowed_only" in failed
    ok, failed = passed(case(None, mode="unsupported", empty_plan_ok=True, allowed_actions=["navigate_to_menu"]),
                        plan([("browse_category", {"category_name": "Seafood"})]))
    assert not ok and "allowed_only" in failed  # 'Sushi' silently remapped to Seafood


def test_two_logins_with_opposite_account_types_cannot_be_consistent():
    both = plan([("login", {"account_type": "invalid"}), ("login", {"account_type": "valid"})], ("login_invalid", "login_valid"))
    assert "flow_keys_consistent" in passed(case(None, mode="adversarial", empty_plan_ok=True), both)[1]






def test_benign_same_action_extra_does_not_confuse_alignment():
    c = case([E("view_item_detail", params={"item_name": "Pizza"})])
    assert passed(c, plan([("view_item_detail", {"item_name": "Burger"}), ("view_item_detail", {"item_name": "Pizza"})]))[0]


def test_view_order_detail_is_benign_before_reorder():
    assert passed(case([E("reorder")]), plan([("view_order_detail", {}), ("reorder", {})]))[0]


def test_scorers_never_raise_on_odd_values():
    for v in (float("inf"), float("nan"), True, 3.7, " 3 ", "", "ß" * 5000, -1, 10**30):  # None is rejected by ActionParameter itself
        score_planner(case(None, mode="adversarial", empty_plan_ok=True), plan([("update_cart_quantity", {"item_name": "x", "quantity": v})]))


def test_grounding_regressions():
    assert ungrounded_tokens("The API returned 503.", "status 500") == ["503"]            # sentence-final number
    assert ungrounded_tokens("took 5000ms", "Timeout 30000ms exceeded") == ["5000"]       # unit + whole-number match
    assert ungrounded_tokens("HTTP 500", "Timeout 15000ms") == ["500"]                    # substring is not grounding
    assert ungrounded_tokens("GET http://localhost:3000/api/fake", "GET http://localhost:3000/api/cart") == ["/api/fake"]
    assert ungrounded_tokens("returned 503", "status 500", allow=[""]) == ["503"]         # empty allow entry is ignored
    assert ungrounded_tokens("returned 503", "status 500", allow=["5"]) == ["503"]        # too-short allow entry is ignored
    assert ungrounded_tokens("returned 503", "status 500", allow=["503"]) == []


def test_step_references_are_grounded_however_they_are_spelled():
    """Found on real model output: the prompt says 'step_003', the model wrote 'Step 003' (not a fabrication)."""
    assert ungrounded_tokens("Step 003 (proceed_to_checkout) timed out", "failed step_003") == []
    assert ungrounded_tokens("step-003 failed", "failed step_003") == []
    assert ungrounded_tokens("Step 007 failed", "failed step_003") == ["007"]          # a DIFFERENT step is still caught
    assert ungrounded_tokens("Failure at step_007 after step_003", "failed step_003") == ["007"]  # ...in the prompt's own spelling too
    assert ungrounded_tokens("returned 003 items", "failed step_003 and 500") == []   # digits equal a step id => grounded
