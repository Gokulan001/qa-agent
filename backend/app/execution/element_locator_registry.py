# Human-readable description of what each locator expects to find in the UI.
# Used in assertion failure messages so the user sees "Expected: 'Email or username already in use'"
# instead of just "Locator expected to be visible".
LOCATOR_DESCRIPTIONS = {
    "logout_button":       "Sign out button",
    "checkout_button":     "Proceed to Checkout link",
    "place_order_button":  "Place Order button",
    "cart_item":           "item in cart",
    "item_title":          "item title heading",
    "tip_selection_group": "tip selection (Show your appreciation)",
    "reorder_button":      "Reorder button",
    "order_confirmation":  "'Order Confirmed!' heading",
    "login_error":         "error message containing 'Invalid'",
    "signup_error":        "error message 'Email or username already in use'",
    "login_page":          "Sign in button",
    "tip_confirmed_text":  "'Tip:' confirmation text",
    "demo_failure_text":   "demo failure text",
}

# ---------------------------------------
# Static Locator Registry
# single-arg lambdas — (page) -> locator
# no data parameter needed — locates by page structure only
# ---------------------------------------
ELEMENT_LOCATOR_REGISTRY = {
    "logout_button":       lambda page: page.get_by_role("button", name="Sign out"),
    "checkout_button":     lambda page: page.get_by_role("link", name="Proceed to Checkout"),
    "place_order_button":  lambda page: page.get_by_role("button", name="Place Order"),
    "cart_item":           lambda page: page.locator("h3.line-clamp-1").first,
    "item_title":          lambda page: page.locator("h1").first,
    "tip_selection_group": lambda page: page.get_by_text("Show your appreciation"),
    "reorder_button":      lambda page: page.get_by_role("button", name="Reorder"),
    "order_confirmation":  lambda page: page.get_by_role("heading", name="Order Confirmed!"),
    "login_error":         lambda page: page.get_by_text("Invalid").first,
    "signup_error":        lambda page: page.get_by_text("Email or username already in use").first,
    "login_page":          lambda page: page.get_by_role("button", name="Sign in"),
    "tip_confirmed_text":  lambda page: page.get_by_text("Tip:").first,
    "demo_failure_text":   lambda page: page.get_by_text("AI_QA_DEMO_TEXT").first,

}

# ---------------------------------------
# Dynamic Locator Registry
# two-arg lambdas — (page, params: dict) -> locator
# params is the full resolved_params dict from step parameters
# scoped by item identity first to avoid matching wrong card
# ---------------------------------------
DYNAMIC_LOCATOR_REGISTRY = {
    # finds h3 containing this specific item name — scoped, not .first
    "cart_item_name":     lambda page, params: page.locator("h3.line-clamp-1", has_text=params["item_name"]),

    # finds cart card containing this item, then its quantity span
    "cart_quantity_span": lambda page, params: page.locator("div.rounded-2xl").filter(has=page.locator("h3", has_text=params["item_name"])).locator("span.w-6.text-center.font-semibold"),

    "search_result_item": lambda page, params: page.locator(f"a[href*='{params['search_query'].lower().replace(' ', '-')}']").first,

    "category_heading":   lambda page, params: page.get_by_role("heading", name=params["category_name"]),
    "item_detail_title":  lambda page, params: page.get_by_role("heading", name=params["item_name"])
  }
