from app.models.enums import AssertionType


# -------------------------------------------------------
# Validation Profile Registry
# keyed by outcome string
# assertions: list of AssertionSpec-compatible dicts
# -------------------------------------------------------
ACTION_VALIDATION_PROFILES = {

    "login_success": {
        "assertions": [
            {"assertion_key": "logout_button_visible", "assertion_type": AssertionType.ELEMENT_VISIBLE, "locator_key": "logout_button", "parameter_keys": []},
        ]
    },

    "login_failure": {
        "assertions": [
            {"assertion_key": "login_error_visible", "assertion_type": AssertionType.ELEMENT_VISIBLE, "locator_key": "login_error", "parameter_keys": []},
        ]
    },

    "signup_success": {
        "assertions": [
            {"assertion_key": "logout_button_visible", "assertion_type": AssertionType.ELEMENT_VISIBLE, "locator_key": "logout_button", "parameter_keys": []},
        ]
    },

    "signup_failure": {
        "assertions": [
            {"assertion_key": "signup_error_visible", "assertion_type": AssertionType.ELEMENT_VISIBLE, "locator_key": "signup_error", "parameter_keys": []},
        ]
    },

    "logout_completed": {
        "assertions": [
            {"assertion_key": "login_page_loaded", "assertion_type": AssertionType.ELEMENT_VISIBLE, "locator_key": "login_page", "parameter_keys": []},
        ]
    },

    "menu_loaded": {
        "assertions": [
            {"assertion_key": "menu_url", "assertion_type": AssertionType.URL_CONTAINS, "locator_key": None, "parameter_keys": []},
        ]
    },

    "category_browsed": {
        "assertions": [
            {"assertion_key": "category_heading_visible", "assertion_type": AssertionType.ELEMENT_TEXT_CONTAINS, "locator_key": "category_heading", "parameter_keys": ["category_name"]},
        ]
    },

    "item_detail_viewed": {
        "assertions": [
            {"assertion_key": "item_title_visible", "assertion_type": AssertionType.ELEMENT_TEXT_CONTAINS, "locator_key": "item_detail_title", "parameter_keys": ["item_name"]},
        ]
    },

    "menu_searched": {
        "assertions": [
            {"assertion_key": "search_result_visible", "assertion_type": AssertionType.ELEMENT_VISIBLE, "locator_key": "search_result_item", "parameter_keys": ["search_query"]},
        ]
    },

    "item_added_to_cart": {
        "assertions": [
            {"assertion_key": "checkout_button_visible",  "assertion_type": AssertionType.ELEMENT_VISIBLE,       "locator_key": "checkout_button", "parameter_keys": []},
            {"assertion_key": "cart_item_name_match",     "assertion_type": AssertionType.ELEMENT_TEXT_CONTAINS, "locator_key": "cart_item_name",  "parameter_keys": ["item_name"]},
        ]
    },

    "cart_viewed": {
        "assertions": [
            {"assertion_key": "cart_item_visible", "assertion_type": AssertionType.ELEMENT_VISIBLE, "locator_key": "cart_item", "parameter_keys": []},
        ]
    },

    "cart_quantity_updated": {
        "assertions": [
            {"assertion_key": "cart_quantity_match", "assertion_type": AssertionType.ELEMENT_TEXT_CONTAINS, "locator_key": "cart_quantity_span", "parameter_keys": ["quantity", "item_name"]},
        ]
    },

    "cart_item_removed": {
        "assertions": [
            {"assertion_key": "cart_item_gone", "assertion_type": AssertionType.ELEMENT_NOT_VISIBLE, "locator_key": "cart_item_name", "parameter_keys": ["item_name"]},
        ]
    },

    "checkout_loaded": {
        "assertions": [
            {"assertion_key": "place_order_button_visible", "assertion_type": AssertionType.ELEMENT_VISIBLE, "locator_key": "place_order_button", "parameter_keys": []},
        ]
    },

    "checkout_address_valid": {
        "assertions": [
            {"assertion_key": "place_order_button_visible", "assertion_type": AssertionType.ELEMENT_VISIBLE, "locator_key": "place_order_button", "parameter_keys": []},
        ]
    },

    "checkout_address_invalid": {
        "assertions": [
            {"assertion_key": "checkout_url", "assertion_type": AssertionType.URL_CONTAINS, "locator_key": None, "parameter_keys": []},
        ]
    },

    "tip_selected": {
        "assertions": [
            {"assertion_key": "tip_confirmed", "assertion_type": AssertionType.TEXT_VISIBLE, "locator_key": "tip_confirmed_text", "parameter_keys": []},
        ]
    },

    "order_placed": {
        "assertions": [
            {"assertion_key": "order_confirmation_visible", "assertion_type": AssertionType.ELEMENT_VISIBLE, "locator_key": "order_confirmation", "parameter_keys": []},
        ]
    },

    "order_history_viewed": {
        "assertions": [
            {"assertion_key": "orders_url", "assertion_type": AssertionType.URL_CONTAINS, "locator_key": None, "parameter_keys": []},
        ]
    },

    "order_detail_viewed": {
        "assertions": [
            {"assertion_key": "reorder_button_visible", "assertion_type": AssertionType.ELEMENT_VISIBLE, "locator_key": "reorder_button", "parameter_keys": []},
        ]
    },

    "reorder_initiated": {
        "assertions": [
            {"assertion_key": "cart_url",          "assertion_type": AssertionType.URL_CONTAINS,    "locator_key": None,         "parameter_keys": []},
            {"assertion_key": "cart_item_visible", "assertion_type": AssertionType.ELEMENT_VISIBLE, "locator_key": "cart_item",  "parameter_keys": []},
        ]
    },

    "profile_viewed": {
        "assertions": [
            {"assertion_key": "profile_url", "assertion_type": AssertionType.URL_CONTAINS, "locator_key": None, "parameter_keys": []},
        ]
    },

    "profile_address_updated": {
        "assertions": [
            {"assertion_key": "profile_url", "assertion_type": AssertionType.URL_CONTAINS, "locator_key": None, "parameter_keys": []},
        ]
    },

    "profile_address_invalid": {
        "assertions": [
            {"assertion_key": "profile_url", "assertion_type": AssertionType.URL_CONTAINS, "locator_key": None, "parameter_keys": []},
        ]
    },

    # Demo-only profile — AI_QA_DEMO_TEXT never exists on any real page.
    # Used by ASSERTION_FAILURE / RERUN / REPLAN demo scenarios for guaranteed deterministic failure.
    "demo_assertion_failure": {
        "assertions": [
            {"assertion_key": "demo_text_visible", "assertion_type": AssertionType.TEXT_VISIBLE, "locator_key": "demo_failure_text", "parameter_keys": []},
        ]
    },
}


# -------------------------------------------------------
# Single-outcome actions — deterministic mapping
# -------------------------------------------------------
ACTION_OUTCOME_MAP = {
    "login":                     "login_success",
    "signup":                    "signup_success",
    "logout":                    "logout_completed",
    "navigate_to_menu":          "menu_loaded",
    "browse_category":           "category_browsed",
    "view_item_detail":          "item_detail_viewed",
    "search_menu":               "menu_searched",
    "add_item_to_cart":          "item_added_to_cart",
    "view_cart":                 "cart_viewed",
    "update_cart_quantity":      "cart_quantity_updated",
    "remove_cart_item":          "cart_item_removed",
    "proceed_to_checkout":       "checkout_loaded",
    "select_tip":                "tip_selected",
    "place_order":               "order_placed",
    "view_order_history":        "order_history_viewed",
    "view_order_detail":         "order_detail_viewed",
    "reorder":                   "reorder_initiated",
    "view_profile":              "profile_viewed",
}


# -------------------------------------------------------
# Dual-outcome actions — resolved via (action, flow_key)
# -------------------------------------------------------
DUAL_OUTCOME_MAP = {
    ("login", "login_valid"):                           "login_success",
    ("login", "login_invalid"):                         "login_failure",
    ("signup", "signup_valid"):                         "signup_success",
    ("signup", "signup_invalid"):                       "signup_failure",
    ("fill_checkout_address", "checkout_valid"):        "checkout_address_valid",
    ("fill_checkout_address", "checkout_invalid"):      "checkout_address_invalid",
    ("update_profile_address", "profile_address_valid"):   "profile_address_updated",
    ("update_profile_address", "profile_address_invalid"): "profile_address_invalid",
}


# -------------------------------------------------------
# Resolver
# -------------------------------------------------------
def resolve_validation_profile(action_name: str, flow_template_keys: list[str]) -> dict | None:
    # Dual-outcome checked first — explicit flow context overrides the default
    for flow_key in flow_template_keys:
        outcome_key = DUAL_OUTCOME_MAP.get((action_name, flow_key))
        if outcome_key:
            return ACTION_VALIDATION_PROFILES.get(outcome_key)

    # Fall back to single-outcome default
    outcome_key = ACTION_OUTCOME_MAP.get(action_name)
    if not outcome_key:
        return None

    return ACTION_VALIDATION_PROFILES.get(outcome_key)
