"""Deterministic checks on the plan the planner LLM returns.

The system prompt only asks the model to behave; this code enforces it. A plan with problems is sent back to the model once with the
exact problems listed, and if it is still invalid the run stops before anything is executed.
"""

from app.actions.flavorjet import _PLACEHOLDER_PATTERN, _PLACEHOLDER_TOKENS
from app.models.schemas import TestExecutionPlan


class PlanValidationError(ValueError):
    """The planner's answer is still invalid after the correction attempt. `plan` is the last rejected plan."""

    def __init__(self, problems: list[str], plan: TestExecutionPlan):
        super().__init__("Planner returned an invalid plan: " + "; ".join(problems))
        self.problems = problems
        self.plan = plan


def _is_placeholder(value) -> bool:
    if not isinstance(value, str):
        return False
    text = value.strip()
    return not text or text.lower() == "default" or bool(_PLACEHOLDER_PATTERN.match(text)) or text.upper() in _PLACEHOLDER_TOKENS


def _is_whole_number(value) -> bool:
    if isinstance(value, bool):
        return False
    if isinstance(value, (int, float)):
        return float(value).is_integer()
    return isinstance(value, str) and value.strip().lstrip("-").isdigit()  # the executor calls int() on the text, so "2.0" would crash


def find_plan_problems(plan: TestExecutionPlan, supported_actions: dict, user_instruction: str = "") -> list[str]:
    """Human-readable problems that make a plan unsafe to execute. An empty plan is valid here (the executor refuses it)."""
    problems: list[str] = []
    for step in plan.planned_steps:
        name = step.action_name
        spec = supported_actions.get(name)
        if spec is None:
            problems.append(f"'{name}' is not a supported action")
            continue

        allowed = spec["supported_parameters"]
        for param in step.parameters:
            rule = allowed.get(param.key)
            if param.key not in allowed:
                problems.append(f"{name}: '{param.key}' is not a supported parameter")
            elif _is_placeholder(param.value):
                problems.append(f"{name}.{param.key}={param.value!r} is a placeholder; omit the parameter instead")
            elif isinstance(rule, list) and str(param.value) not in rule:
                problems.append(f"{name}.{param.key}={param.value!r} must be one of {rule}")
            elif rule == "integer" and not _is_whole_number(param.value):
                problems.append(f"{name}.{param.key}={param.value!r} must be a whole number")

        # quick_add_item has no post-step validation profile, so a failed quick add would not be detected.
        if name == "quick_add_item" and "quick" not in user_instruction.lower():
            problems.append("'quick_add_item' is not verified after the step; use 'add_item_to_cart' unless the instruction asks for a quick add")
    return problems
