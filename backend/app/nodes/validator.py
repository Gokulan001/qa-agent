from datetime import datetime
import json

from playwright.sync_api import Page, expect

from app.execution.screenshot_capture import capture_screenshot
from app.models.enums import AssertionType, ExecutionStatus
from app.models.schemas import (
    QAAgentRuntimeState, TestValidationResult,
    ValidationAssertion, ValidationFailure,
)
from app.streaming.event_bus import publish


def pretty_print_playwright_error(validation_error: Exception):

    error_message = str(validation_error)

    formatted_output = error_message.replace("\\n", "\n")

    print("\n========== PLAYWRIGHT DEBUG DUMP ==========\n")
    print(formatted_output)
    print("\n===========================================\n")

# ---------------------------------------
# Text Visibility Validator
# ---------------------------------------
def validate_text_visibility(page: Page, assertion: ValidationAssertion):
  expected_text = assertion.expected_value

  try:
    expect(page.get_by_text(expected_text)).to_be_visible()
    print(f"Text {expected_text} is visible")
    return {
      "passed": True,
      "actual_value": expected_text,
      "failure_reason": None
    }

  except Exception as validation_error:
    print(f"Text {expected_text} is not visible with this error - {validation_error}")
    # pretty_print_playwright_error(validation_error)
    return {
      "passed": False,
      "actual_value": None,
      "failure_reason": str(validation_error)
    }

# ---------------------------------------
# URL Validator
# ---------------------------------------
def validate_url_conditions(page: Page, assertion: ValidationAssertion):
  expected_url_fragment = assertion.expected_value

  current_url = page.url

  if expected_url_fragment in current_url:
    print(f"URL contains {expected_url_fragment}")
    return {
      "passed": True,
      "actual_value": current_url,
      "failure_reason": None
    }

  print(f"URL does not contain {expected_url_fragment}")
  return {
      "passed": False,
      "actual_value": current_url,
      "failure_reason": "Expected URL fragment not found"
    }

# ---------------------------------------
# Element Visibility Validator
# ---------------------------------------
ELEMENT_LOCATOR_REGISTRY = {
  "logout_button": lambda page: page.get_by_role("button", name="Sign out"),
  "checkout_button": lambda page: page.get_by_role("link", name="Proceed to checkout"),
  "place_order_button": lambda page: page.get_by_role("button", name="Place Order"),
  "item_title": lambda page: page.locator("h1").first,
  "cart_item": lambda page: page.locator("h3.line-clamp-1").first,
  "tip_selection_group": lambda page: page.get_by_text("Show your appreciation for our delivery team"),
  "reorder_button": lambda page: page.get_by_role("button", name="Reorder"),
  "order_confirmation_heading": lambda page: page.get_by_role("heading", name="Order Confirmed!"),
  }

def validate_element_visibility(page: Page, assertion: ValidationAssertion):
  locator_value = assertion.expected_value

  if locator_value not in ELEMENT_LOCATOR_REGISTRY:
    print(f"Unsupported locator key: {locator_value}")
    raise ValueError(f"Unsupported locator key: {locator_value}")

  locator = ELEMENT_LOCATOR_REGISTRY[locator_value](page)
  try:
    print(f"Element {locator_value} is visible")
    expect(locator).to_be_visible()

    return {
      "passed": True,
      "actual_value": locator_value,
      "failure_reason": None
    }

  except Exception as validation_error:
    print(f"Element {locator_value} is not visible with this error - {validation_error}")
    return {
      "passed": False,
      "actual_value": None,
      "failure_reason": str(validation_error)
    }

def validate_api_status(page: Page, assertion: ValidationAssertion):
  # TODO: Add API status validation
  return {
    "passed": True,
    "actual_value": "200",
    "failure_reason": None
  }

# ---------------------------------------
# Assertion Validator Registry
# ---------------------------------------
ASSERTION_VALIDATOR_REGISTRY = {
  AssertionType.TEXT_VISIBLE: validate_text_visibility,
  AssertionType.URL_CONTAINS: validate_url_conditions,
  AssertionType.ELEMENT_VISIBLE: validate_element_visibility,
  AssertionType.API_STATUS: validate_api_status
}

# ---------------------------------------
# Assertion Evaluation Engine
# ---------------------------------------
def evaluate_execution_assertions(page: Page, validation_assertions: list[ValidationAssertion]):
  passed_assertions = []
  failed_assertions = []
  failure_screenshots = []

  for assertion in validation_assertions:
    print(f"\nEvaluating Assertion: {assertion.assertion_type}")
    validator_function = ASSERTION_VALIDATOR_REGISTRY[assertion.assertion_type]
    validation_response = validator_function(page=page, assertion=assertion)
    if validation_response["passed"]:
      print(f"Passed Assertion: {assertion.assertion_id}")
      passed_assertions.append(assertion.assertion_id)
      print(f"\nPassed Assertion: {passed_assertions}\n")
    else:
      print(f"Failed Assertion: {assertion.assertion_id}")
      failed_assertions.append(
        ValidationFailure(
          assertion_id=assertion.assertion_id,
          failed_step_id="unknown",
          expected_value=assertion.expected_value,
          actual_value=str(validation_response["actual_value"]),
          failure_reason=validation_response["failure_reason"]
        )
      )
      screenshot = capture_screenshot(page=page, name=assertion.assertion_id, step_id="validation")
      if screenshot:
        failure_screenshots.append(screenshot)

  if len(failed_assertions) > 0:
    print("\nValidation Failed\n")
    overall_status = ExecutionStatus.FAILED
    validation_summary = ("One or more assertions failed")
  else:
    print("\nValidation Passed\n")
    overall_status = ExecutionStatus.PASSED
    validation_summary = ("All assertions passed")

  print(f"\nPassed Assertions: {passed_assertions}")
  return TestValidationResult(
    validation_status=overall_status,
    passed_assertions=passed_assertions,
    failed_assertions=failed_assertions,
    validation_summary=validation_summary,
    validated_at=datetime.now()
  ), failure_screenshots

# ---------------------------------------
# Validator Node
# ---------------------------------------
def execution_validator_node(state: QAAgentRuntimeState):
  publish(state["run_id"], {"type": "node_started", "node": "validator"})
  step_results = state.get("step_verification_results") or []

  passed_assertions = []
  failed_assertions = []

  for step in step_results:
    passed_assertions.extend(step.passed_assertion_keys)
    failed_assertions.extend(step.failed_assertions)

  if failed_assertions:
    overall_status = ExecutionStatus.FAILED
    validation_summary = "One or more assertions failed"
  else:
    overall_status = ExecutionStatus.PASSED
    validation_summary = "All assertions passed"

  validation_result = TestValidationResult(
    validation_status=overall_status,
    passed_assertions=passed_assertions,
    failed_assertions=failed_assertions,
    validation_summary=validation_summary,
    validated_at=datetime.now()
  )

  print(f"\nValidation complete: {overall_status.value}")
  print(f"Passed: {passed_assertions}")
  print(f"Failed: {[f.assertion_id for f in failed_assertions]}")

  publish(state["run_id"], {"type": "node_finished", "node": "validator"})
  return {
    "validation_result": validation_result,
    "current_execution_status": overall_status,
    "llm_fallbacks": [],  # each pass starts clean; the analyzer and reporter add to it again if they fall back
    "updated_at": datetime.now()
  }
