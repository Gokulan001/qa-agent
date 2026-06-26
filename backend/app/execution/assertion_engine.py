from playwright.async_api import Page, expect

from app.models.enums import AssertionType
from app.models.schemas import AssertionSpec, ValidationFailure
from app.execution.element_locator_registry import ELEMENT_LOCATOR_REGISTRY, DYNAMIC_LOCATOR_REGISTRY, LOCATOR_DESCRIPTIONS


def resolve_params(spec: AssertionSpec, step_parameters: list) -> dict:
    return {
        key: next((p.value for p in step_parameters if p.key == key), None)
        for key in spec.parameter_keys
    }


async def evaluate_assertion(
    page: Page,
    spec: AssertionSpec,
    step_parameters: list
) -> dict:

    resolved_params = resolve_params(spec, step_parameters)

    try:
        if spec.assertion_type == AssertionType.ELEMENT_VISIBLE:
            if spec.parameter_keys:
                locator = DYNAMIC_LOCATOR_REGISTRY[spec.locator_key](page, resolved_params)
            else:
                locator = ELEMENT_LOCATOR_REGISTRY[spec.locator_key](page)
            await expect(locator).to_be_visible()

        elif spec.assertion_type == AssertionType.ELEMENT_NOT_VISIBLE:
            locator = DYNAMIC_LOCATOR_REGISTRY[spec.locator_key](page, resolved_params)
            await expect(locator).to_have_count(0)

        elif spec.assertion_type == AssertionType.ELEMENT_TEXT_CONTAINS:
            locator = DYNAMIC_LOCATOR_REGISTRY[spec.locator_key](page, resolved_params)
            value = str(resolved_params[spec.parameter_keys[0]]) if spec.parameter_keys else ""
            await expect(locator).to_contain_text(value, ignore_case=True)

        elif spec.assertion_type == AssertionType.ELEMENT_VALUE_EQUALS:
            locator = DYNAMIC_LOCATOR_REGISTRY[spec.locator_key](page, resolved_params)
            value = str(resolved_params[spec.parameter_keys[0]]) if spec.parameter_keys else ""
            await expect(locator).to_have_value(value)

        elif spec.assertion_type == AssertionType.URL_CONTAINS:
            assert spec.assertion_key.replace("_url", "").replace("_", "/") in page.url, \
                f"URL '{page.url}' does not contain expected fragment"

        elif spec.assertion_type == AssertionType.TEXT_VISIBLE:
            locator = ELEMENT_LOCATOR_REGISTRY[spec.locator_key](page)
            await expect(locator).to_be_visible()

        print(f"[Assertion PASS] {spec.assertion_key}")
        return {"passed": True, "actual_value": None, "failure_reason": None}

    except Exception as e:
        # Build a user-readable message: what the UI was expected to show, not a Playwright internal
        description = LOCATOR_DESCRIPTIONS.get(spec.locator_key) if spec.locator_key else None
        if description:
            reason = f"Expected to see: '{description}' — but it was not found on the page"
        else:
            raw = str(e)
            first_line = raw.split("\n")[0].split("Call log:")[0].strip()
            reason = first_line[:200] if first_line else raw[:200]
        print(f"[Assertion FAIL] {spec.assertion_key} — {reason}")
        return {"passed": False, "actual_value": None, "failure_reason": reason}
