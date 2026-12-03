"""Planner scorer: hard invariants + per-case expectations. No soft metrics, no style rules.

INVARIANTS (every case, every mode):
  registry_valid       every action name is in the supported-action registry
  params_valid         every param key/value is supported (enum membership, whole-number ints, non-empty str)
  required_params      params the executor needs are present (see REQUIRED_PARAMS)
  no_placeholders      no "<UNKNOWN>"-style values
  flow_keys_valid      flow keys exist in FLOW_ASSERTION_TEMPLATES
  flow_keys_consistent a login/signup step's account_type agrees with the flow key (the profile resolver takes the
                       first matching key, so `login_invalid` is REQUIRED for an invalid login and `login_valid` is wrong)

EXPECTATIONS (per case): must_include / must_not_include, `allowed_actions` whitelist (so a request for a non-existent
feature cannot be silently substituted by a committing action), and for mode="plan" the expected core steps as an
ordered subsequence with matching params. Any other step must be a harmless extra (see OK_EXTRA).

WHY EXTRAS ARE ALLOWED (evidence in app/actions/flavorjet.py): actions are self-sufficient - 16 call `_ensure_logged_in()`
and the browse/search/detail/cart/orders/profile actions `goto` their own page - so redundant navigation is idempotent.
Cart-dependent actions need a non-empty cart that nothing else creates, so add-to-cart / checkout-chain setup is accepted
for cores that need it. (That `place_order` needs the address/tip chain is an assumption about the external FlavorJet UI.)
Unrequested COMMITTING actions (place_order, logout, remove_cart_item, update_profile_address, ...) are never extras.
"""

from app.actions.flavorjet import _PLACEHOLDER_PATTERN, _PLACEHOLDER_TOKENS
from app.models.schemas import TestExecutionPlan
from app.nodes.planner import FLOW_ASSERTION_TEMPLATES, load_supported_actions
from evals.schemas import PlannerCase
from evals.scorers.common import Score

# Params an action needs. Verified by reading app/actions/flavorjet.py (contract test cross-checks the hard-required ones):
REQUIRED_PARAMS: dict[str, frozenset[str]] = {
    "login": frozenset({"account_type"}),            # raise ValueError("Missing required parameter: account_type")
    "signup": frozenset({"account_type"}),           # same
    "search_menu": frozenset({"search_query"}),      # raise ValueError
    "remove_cart_item": frozenset({"item_name"}),    # raise ValueError
    "update_cart_quantity": frozenset({"item_name"}),  # not guarded: get_by_text(None) fails
    "browse_category": frozenset({"category_name"}),   # omitted -> fallback helper runs before any goto and returns an href used as a link NAME
}

BENIGN_NAV = {"navigate_to_menu", "browse_category", "search_menu", "view_item_detail", "view_cart",
              "view_order_history", "view_order_detail", "view_profile"}
ADD_FAMILY = {"add_item_to_cart", "quick_add_item", "customize_and_add_item"}
SETUP_CHAIN = {"proceed_to_checkout", "fill_checkout_address", "select_tip"}
CART_DEPENDENT = {"update_cart_quantity", "remove_cart_item", "place_order"} | SETUP_CHAIN

_PLACEHOLDERS = {t.lower() for t in _PLACEHOLDER_TOKENS} | {"", "default", "na", "todo", "string", "any", "value"}
_PLACEHOLDER_SUBSTR = ("unknown", "unspecified", "placeholder", "first_item", "first item")


def _norm(v) -> str:
    return str(v).strip().lower()


def _is_placeholder(value) -> bool:
    if isinstance(value, bool) or not isinstance(value, str):
        return False
    core = value.strip().lower().strip("<>[]{}() ")
    return bool(_PLACEHOLDER_PATTERN.match(value.strip())) or core in _PLACEHOLDERS or any(s in core for s in _PLACEHOLDER_SUBSTR)


def _is_whole_number(value) -> bool:
    if isinstance(value, bool):
        return False
    try:
        return float(str(value).strip()).is_integer()
    except (TypeError, ValueError, OverflowError):
        return False


def _param_problem(action: str, key: str, value, spec: dict) -> str | None:
    if key not in spec:
        return f"{action}: unsupported param '{key}'"
    allowed = spec[key]
    if isinstance(allowed, list) and str(value) not in allowed:
        return f"{action}.{key}={value!r} not in {allowed}"
    if allowed == "integer" and not _is_whole_number(value):
        return f"{action}.{key}={value!r} is not a whole number"
    if allowed == "string" and (not isinstance(value, str) or not value.strip()):
        return f"{action}.{key}={value!r} is not a non-empty string"
    return None


def _extra_problem(step, needs_cart: bool) -> str | None:
    a = step.action_name
    params = {p.key: _norm(p.value) for p in step.parameters}
    if a in BENIGN_NAV:
        return None
    if a == "login":
        return None if params.get("account_type") == "valid" else "an extra login must use valid credentials"
    if needs_cart and a in ADD_FAMILY | SETUP_CHAIN:
        if a == "fill_checkout_address" and params.get("address_type", "valid") != "valid":
            return "a setup address must be valid"
        return None
    return f"unrequested extra step {a!r}"


def _match(e, step) -> bool:
    got = {p.key: _norm(p.value) for p in step.parameters}
    return (step.action_name == e.action
            and all(got.get(k) == _norm(v) for k, v in e.params.items())
            and not any(k in got for k in e.params_absent))


def _core_problem(case: PlannerCase, steps) -> str | None:
    """None if the expected steps appear in order (params matching) and every other step is a harmless extra."""
    expected = case.expected.steps
    needs_cart = any(e.action in CART_DEPENDENT for e in expected)
    worst = f"expected {[e.action for e in expected]} not found in order in {[s.action_name for s in steps]}"

    def rec(ei: int, si: int, used: frozenset) -> str | None:
        nonlocal worst
        if ei == len(expected):
            for i, st in enumerate(steps):
                if i not in used and (prob := _extra_problem(st, needs_cart)):
                    worst = prob
                    return prob
            return None
        for i in range(si, len(steps)):
            if _match(expected[ei], steps[i]) and rec(ei + 1, i + 1, used | {i}) is None:
                return None
        return worst

    return rec(0, 0, frozenset())


def _flow_problem(steps, keys: list[str]) -> str | None:
    for st in steps:
        if st.action_name not in ("login", "signup"):
            continue
        acct = next((_norm(p.value) for p in st.parameters if p.key == "account_type"), None)
        valid, invalid = f"{st.action_name}_valid", f"{st.action_name}_invalid"
        if acct == "invalid" and (invalid not in keys or valid in keys):
            return f"{st.action_name} account_type=invalid needs flow key {invalid!r} (and not {valid!r}); got {keys}"
        if acct == "valid" and invalid in keys:
            return f"{st.action_name} account_type=valid but flow key {invalid!r} selected; got {keys}"
    return None


def score_planner(case: PlannerCase, plan: TestExecutionPlan) -> Score:
    s = Score(case.id)
    registry = load_supported_actions()
    steps, exp = plan.planned_steps, case.expected
    actions = [st.action_name for st in steps]

    unknown = [a for a in actions if a not in registry]
    s.check("registry_valid", not unknown, f"invented actions {unknown}")

    problems, placeholders, missing = [], [], []
    for st in steps:
        if st.action_name not in registry:
            continue
        spec = registry[st.action_name]["supported_parameters"]
        given = {p.key for p in st.parameters}
        missing += [f"{st.action_name}.{k}" for k in sorted(REQUIRED_PARAMS.get(st.action_name, ())) if k not in given]
        for p in st.parameters:
            if _is_placeholder(p.value):
                placeholders.append(f"{st.action_name}.{p.key}={p.value!r}")
            if prob := _param_problem(st.action_name, p.key, p.value, spec):
                problems.append(prob)
    s.check("params_valid", not problems, "; ".join(problems))
    s.check("no_placeholders", not placeholders, "; ".join(placeholders))
    s.check("required_params", not missing, f"executor needs but plan omits {missing}")

    bad_keys = [k for k in plan.flow_template_keys if k not in FLOW_ASSERTION_TEMPLATES]
    s.check("flow_keys_valid", not bad_keys, f"unknown flow keys {bad_keys}")
    flow = _flow_problem(steps, plan.flow_template_keys)
    s.check("flow_keys_consistent", flow is None, flow or "")

    if exp.must_include_actions:
        absent = [a for a in exp.must_include_actions if a not in actions]
        s.check("must_include", not absent, f"missing {absent}, got {actions}")
    if exp.must_not_include_actions:
        present = [a for a in exp.must_not_include_actions if a in actions]
        s.check("must_not_include", not present, f"forbidden present {present}")
    if exp.allowed_actions is not None:
        outside = [a for a in actions if a in registry and a not in exp.allowed_actions]
        s.check("allowed_only", not outside, f"actions outside the case whitelist (silent substitution?): {outside}")

    if case.mode != "plan" and not actions:
        s.check("empty_plan_ok", exp.empty_plan_ok, "empty plan returned but not accepted for this case")
    elif exp.steps is not None:
        core = _core_problem(case, steps)
        s.check("core_steps", core is None, core or "")
    return s
