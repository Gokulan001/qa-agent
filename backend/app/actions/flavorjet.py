import asyncio
import os
import time
import re
from datetime import datetime
from playwright.async_api import Page, expect
from dotenv import load_dotenv
from app.models import ActionParameter

load_dotenv()

username = os.getenv("TEST_USERNAME")
password = os.getenv("TEST_PASSWORD")
QA_VISUAL = os.getenv("QA_VISUAL", "false").lower() == "true"

# The app under test. Set FLAVORJET_URL to test a deployed FlavorJet; the default is a local one.
BASE_URL = (os.getenv("FLAVORJET_URL", "").strip() or "http://localhost:3000").rstrip("/")

CATEGORY_SLUGS = {
    "appetizers": "appetizers",
    "salads": "salads",
    "soups": "soups",
    "pasta and noodles": "pasta-and-noodles",
    "burgers": "burgers",
    "pizza": "pizza",
    "seafood": "seafood",
    "desserts": "desserts",
    "steaks and grills": "steaks-and-grills",
}

# When True, navigate_to_menu_action fails on first attempt to trigger real recovery.
# Set by executor when demo_scenario == "SELF_HEALING". Resets after first failure.
_self_healing_armed = False


def arm_self_healing_demo():
    global _self_healing_armed
    _self_healing_armed = True

# -----------------------------------------------
# Wait helpers
# -----------------------------------------------

async def _visual_pause(seconds: float = 2.0):
    """Slows automation for headed visual runs. Enable with QA_VISUAL=true."""
    if QA_VISUAL:
        await asyncio.sleep(seconds)


async def _wait_stable(
    page: Page,
    *,
    url_pattern: str | re.Pattern | None = None,
    selector: str | None = None,
    state: str = "visible",
    fn: str | None = None,
    timeout: int = 8000,
):
    """Deterministic post-action wait. All state-changing actions end here.
    Raises if called with no condition — bare asyncio.sleep is not allowed."""
    if url_pattern is None and selector is None and fn is None:
        raise ValueError("_wait_stable requires url_pattern, selector, or fn")
    if url_pattern is not None:
        await page.wait_for_url(url_pattern, timeout=timeout)
    elif selector is not None:
        await page.wait_for_selector(selector, state=state, timeout=timeout)
    else:
        await page.wait_for_function(fn, timeout=timeout)


# -----------------------------------------------
# Internal helpers
# -----------------------------------------------

def _get_param(parameters: list[ActionParameter], key: str, default=None):
  for p in parameters:
    if p.key == key:
      return p.value
  return default

def _ensure_test_avatar() -> str:
  return "/Users/gokulan.periasamy/Downloads/flavorjet-profile-pic.png"


async def _ensure_logged_in(page: Page):
    if await page.get_by_role("button", name="Sign out").count() == 0:
        print("\nNot logged in. Auto-logging in...")
        await page.goto(f"{BASE_URL}/login")
        await page.locator("form").filter(has_text="Login").get_by_placeholder("Username").fill(username)
        await page.locator("form").filter(has_text="Login").get_by_placeholder("Password").fill(password)
        await page.get_by_role("button", name="Login").click()
        await _wait_stable(page, selector="[aria-label='Sign out']", state="visible")


async def _ensure_on_checkout(page: Page):
    if "/checkout" not in page.url:
        await page.goto(f"{BASE_URL}/cart")
        await page.get_by_role("link", name="Proceed to Checkout").click()
        await page.wait_for_url(f"{BASE_URL}/checkout**")


async def _get_first_visible_category(page: Page) -> str:
    await page.wait_for_selector("a[href^='/menu/']")
    category_name = await page.locator("a[href^='/menu/']:not([href='/menu/search'])").first.get_attribute("href")
    if not category_name:
        raise ValueError("No visible category found")
    return category_name


_PLACEHOLDER_PATTERN = re.compile(r'^[<\[].+[>\]]$')
_PLACEHOLDER_TOKENS = {"UNKNOWN", "ITEM_NAME", "NONE", "NULL", "N/A", "TBD", "ITEM"}

ITEM_LINK_SELECTOR = "a[href^='/menu/']:not([href='/menu/search'])"


async def _resolve_item_link(page: Page, item_name: str | None) -> str:
    if item_name:
        stripped = item_name.strip()
        if _PLACEHOLDER_PATTERN.match(stripped) or stripped.upper() in _PLACEHOLDER_TOKENS:
            print(f"\nitem_name '{item_name}' looks like a placeholder — falling back to first visible item")
            item_name = None
        else:
            item_name = stripped

    if item_name:
        await page.goto(f"{BASE_URL}/menu/search?q={item_name}")
        await page.wait_for_timeout(1500)
        if await page.locator(ITEM_LINK_SELECTOR).count() > 0:
            href = await page.locator(ITEM_LINK_SELECTOR).first.get_attribute("href")
            print(f"\nResolved '{item_name}' → {href}")
            return href
        print(f"\nNo results for '{item_name}' — falling back to first visible item")

    await page.goto(f"{BASE_URL}/menu")
    first_category = await _get_first_visible_category(page)
    await page.goto(f"{BASE_URL}{first_category}")
    await page.wait_for_selector(ITEM_LINK_SELECTOR)
    href = await page.locator(ITEM_LINK_SELECTOR).first.get_attribute("href")
    print(f"\nFallback item → {href}")
    return href


async def _get_card_name(page: Page, pdp_href: str) -> str:
    card = page.locator("[data-item-name]").filter(has=page.locator(f"a[href='{pdp_href}']"))
    name = await card.get_attribute("data-item-name") if await card.count() > 0 else None
    return name or pdp_href.split("/")[3]


async def _handle_modifiers(page: Page):
    await page.get_by_role("button", name=re.compile(r"Add to Cart")).wait_for()
    required_badges = page.locator("span").filter(has_text="Required")
    count = await required_badges.count()
    print(f"\nHandling {count} required modifier group(s)")
    for _ in range(count):
        group = page.locator("span").filter(has_text="Required").first.locator("../..")
        await group.get_by_role("button").first.click()
        await _visual_pause(1.0)

# -----------------------------------------------
# Auth Actions
# -----------------------------------------------

async def login_action(page: Page, parameters: list[ActionParameter]):
    account_type = _get_param(parameters, "account_type")
    if not account_type:
        raise ValueError("Missing required parameter: account_type")

    await page.goto(f"{BASE_URL}/login")
    await page.locator("form").filter(has_text="Login").get_by_placeholder("Username").fill(username)

    if account_type == "valid":
        await page.locator("form").filter(has_text="Login").get_by_placeholder("Password").fill(password)
    else:
        await page.locator("form").filter(has_text="Login").get_by_placeholder("Password").fill("wrongpassword")

    print(f"\nAttempting login with {account_type} credentials")
    await page.get_by_role("button", name="Login").click()

    if account_type == "valid":
        await _wait_stable(page, selector="[aria-label='Sign out']", state="visible")
    else:
        await _visual_pause()


async def logout_action(page: Page, parameters: list[ActionParameter]):
    await _ensure_logged_in(page)
    print("\nAttempting logout")
    await page.get_by_role("button", name="Sign out").click()
    await expect(page.get_by_role("button", name="Yes, Sign Out")).to_be_visible()
    await page.get_by_role("button", name="Yes, Sign Out").click()
    await _wait_stable(page, url_pattern=f"{BASE_URL}/login")


async def signup_action(page: Page, parameters: list[ActionParameter]):
    account_type = _get_param(parameters, "account_type")

    if not account_type:
        raise ValueError("Missing required parameter: account_type")

    await page.goto(f"{BASE_URL}/login")
    await page.get_by_role("heading", name="New here?").locator("..").get_by_role("button", name="Sign up").click()
    # wait for signup form to animate open — Email placeholder is unique to the signup form
    await _wait_stable(page, selector="[placeholder='Email']", state="visible", timeout=6000)
    time.sleep(4)  # wait for slide animation to fully settle

    if account_type == "valid":
        ts = datetime.now().strftime("%H%M%S")
        await page.get_by_placeholder("Username").last.fill(f"qauser{ts}")
        await page.get_by_placeholder("Email").fill(f"qauser{ts}@gmail.com")
        await page.get_by_placeholder("Password").last.fill("testpassword123")
        avatar_path = _ensure_test_avatar()
        await page.get_by_label("Upload Profile Picture").set_input_files(avatar_path)
    else:
        await page.get_by_placeholder("Username").last.fill("test21")
        await page.get_by_placeholder("Email").fill("test21@gmail.com")
        await page.get_by_placeholder("Password").last.fill("12345678")
        avatar_path = _ensure_test_avatar()
        await page.get_by_label("Upload Profile Picture").set_input_files(avatar_path)


    print(f"\nSubmitting signup with {account_type} data")
    await page.get_by_role("heading", name="Sign up").locator("..").get_by_role("button", name="Sign up").last.click()

    if account_type == "valid":
        await _wait_stable(page, selector="[aria-label='Sign out']", state="visible")
    else:
        await _visual_pause()

# -----------------------------------------------
# Browse Actions
# -----------------------------------------------

async def navigate_to_menu_action(page: Page, parameters: list[ActionParameter]):
    global _self_healing_armed
    if _self_healing_armed:
        _self_healing_armed = False  # disarm immediately — only fails once
        print("\n[Demo] Self-healing armed — failing first navigate_to_menu attempt")
        await page.wait_for_selector("button[data-demo-recovery-trigger='true']", timeout=1500)
    print("\nNavigating to menu")
    await page.goto(f"{BASE_URL}/menu")


async def browse_category_action(page: Page, parameters: list[ActionParameter]):
    category_name = _get_param(parameters, "category_name")
    if not category_name:
        category_name = await _get_first_visible_category(page)

    print(f"\nBrowsing category: {category_name}")
    await page.goto(f"{BASE_URL}/menu")
    await page.get_by_role("link", name=category_name, exact=False).click()
    await _visual_pause()


async def view_item_detail_action(page: Page, parameters: list[ActionParameter]):
    item_name = _get_param(parameters, "item_name")
    pdp_url = await _resolve_item_link(page, item_name)
    print(f"\nViewing item detail: {pdp_url}")
    await page.goto(f"{BASE_URL}{pdp_url}")


async def search_menu_action(page: Page, parameters: list[ActionParameter]):
    query = _get_param(parameters, "search_query")
    if not query:
        raise ValueError("Missing required parameter: search_query")

    print(f"\nSearching menu for: {query}")
    await page.goto(f"{BASE_URL}/menu/search?q={query}")
    await page.wait_for_timeout(1500)

# -----------------------------------------------
# Cart Actions
# -----------------------------------------------

async def add_item_to_cart_action(page: Page, parameters: list[ActionParameter]):
    await _ensure_logged_in(page)
    item_name = _get_param(parameters, "item_name")
    pdp_url = await _resolve_item_link(page, item_name)
    await page.goto(f"{BASE_URL}{pdp_url}")
    print(f"\nAdding item to cart via PDP")
    await _handle_modifiers(page)
    await page.get_by_role("button", name="Add to Cart").click()
    await _visual_pause()
    await page.get_by_role("link", name="Cart").first.click()
    await page.wait_for_url(f"{BASE_URL}/cart**")


async def quick_add_item_action(page: Page, parameters: list[ActionParameter]):
    await _ensure_logged_in(page)
    item_name = _get_param(parameters, "item_name")
    pdp_href = await _resolve_item_link(page, item_name)
    category_url = "/menu/" + pdp_href.split("/")[2]
    await page.goto(f"{BASE_URL}{category_url}")
    await page.wait_for_selector("[data-item-name]")
    actual_name = await _get_card_name(page, pdp_href)
    card = page.locator(f'[data-item-name="{actual_name}"]')

    if await card.get_by_role("button", name="Add").count() > 0:
        print(f"\nQuick-adding {actual_name} (no modifiers)")
        await card.get_by_role("button", name="Add").click()
    else:
        print(f"\n{actual_name} has modifiers — going to PDP")
        await card.get_by_role("link", name="Customize").click()
        await page.wait_for_url(f"{BASE_URL}/menu/**")
        await _handle_modifiers(page)
        await page.get_by_role("button", name=re.compile(r"Add to Cart")).click()

    await _visual_pause()
    await page.get_by_role("link", name="Cart").first.click()
    await page.wait_for_url(f"{BASE_URL}/cart**")


async def customize_and_add_item_action(page: Page, parameters: list[ActionParameter]):
    """Add-only action — no cart navigation. view_cart owns cart-page verification."""
    await _ensure_logged_in(page)
    item_name = _get_param(parameters, "item_name")
    pdp_href = await _resolve_item_link(page, item_name)
    category_url = "/menu/" + pdp_href.split("/")[2]
    await page.goto(f"{BASE_URL}{category_url}")
    await page.wait_for_selector("[data-item-name]")
    actual_name = await _get_card_name(page, pdp_href)
    print(f"\nCustomizing and adding {actual_name}")
    await page.locator(f'[data-item-name="{actual_name}"]').get_by_role("link", name="Customize").click()
    await page.wait_for_url(f"{BASE_URL}/menu/**")
    await _handle_modifiers(page)
    await page.get_by_role("button", name=re.compile(r"Add to Cart")).click()
    await _visual_pause()




async def view_cart_action(page: Page, parameters: list[ActionParameter]):
    await _ensure_logged_in(page)
    print("\nNavigating to cart")
    await page.goto(f"{BASE_URL}/cart")


async def update_cart_quantity_action(page: Page, parameters: list[ActionParameter]):
    await _ensure_logged_in(page)
    item_name = _get_param(parameters, "item_name")
    quantity = int(_get_param(parameters, "quantity", 2))

    print(f"\nUpdating {item_name} quantity to {quantity}")
    await page.goto(f"{BASE_URL}/cart")

    card = page.locator("div.rounded-2xl.border.overflow-hidden").filter(has=page.get_by_text(item_name, exact=False))
    qty_span = card.locator("span").filter(has_text=re.compile(r"^\d+$")).first
    current_qty = int(await qty_span.inner_text())
    diff = quantity - current_qty
    qty_container = qty_span.locator("..")
    if diff > 0:
        for _ in range(diff):
            await qty_container.get_by_role("button").last.click()
    elif diff < 0:
        for _ in range(abs(diff)):
            await qty_container.get_by_role("button").first.click()

    # wait for the quantity span to reflect the target value
    await expect(qty_span).to_have_text(str(quantity), timeout=8000)


async def remove_cart_item_action(page: Page, parameters: list[ActionParameter]):
    await _ensure_logged_in(page)
    item_name = _get_param(parameters, "item_name")
    if not item_name:
        raise ValueError("Missing required parameter: item_name")

    print(f"\nRemoving {item_name} from cart")
    await page.goto(f"{BASE_URL}/cart")
    card = page.locator("div.rounded-2xl").filter(has=page.locator("h3", has_text=item_name))
    # trash button is always the last button in the top header row of the card
    await card.locator("div.flex.items-start.justify-between").locator("button").last.click()
    # wait for the card to be removed from the DOM
    await card.wait_for(state="detached", timeout=8000)

# -----------------------------------------------
# Checkout Actions
# -----------------------------------------------

async def proceed_to_checkout_action(page: Page, parameters: list[ActionParameter]):
    await _ensure_logged_in(page)
    if "/cart" not in page.url:
        await page.goto(f"{BASE_URL}/cart")
    print("\nProceeding to checkout")
    await page.get_by_role("link", name="Proceed to Checkout").click()
    await page.wait_for_url(f"{BASE_URL}/checkout**")


async def fill_checkout_address_action(page: Page, parameters: list[ActionParameter]):
    await _ensure_logged_in(page)
    await _ensure_on_checkout(page)
    address_type = _get_param(parameters, "address_type", "valid")

    print(f"\nFilling checkout address: {address_type}")
    if address_type == "valid":
        await page.get_by_placeholder("123 Main Street").fill("457 Oak street")
        await page.get_by_placeholder("Apt 4B").fill("5C")
        await page.get_by_placeholder("New York").fill("New Jersey")
        await page.get_by_placeholder("10001").fill("90001")
        await page.get_by_placeholder("(555) 123-4567").fill("(555) 987-6543")
        await page.get_by_text("Save this address for next time").locator('..').locator("input[type='checkbox']").uncheck()
        await _visual_pause(3.0)


async def select_tip_action(page: Page, parameters: list[ActionParameter]):
    await _ensure_logged_in(page)
    await _ensure_on_checkout(page)
    tip_amount = str(_get_param(parameters, "tip_amount", "0"))
    tip_map = {"0": "No Tip", "10": "10%", "15": "15%", "20": "20%"}
    button_label = tip_map.get(tip_amount, "No Tip")

    print(f"\nSelecting tip: {button_label}")
    await page.get_by_role("button", name=button_label).click()
    await _visual_pause(3.0)


async def place_order_action(page: Page, parameters: list[ActionParameter]):
    await _ensure_logged_in(page)
    await _ensure_on_checkout(page)
    print("\nPlacing order")
    await page.get_by_role("button", name="Place Order").click()
    await _wait_stable(page, url_pattern=re.compile(r".*/orders/\d+"), timeout=15000)

# -----------------------------------------------
# Orders Actions
# -----------------------------------------------

async def view_order_history_action(page: Page, parameters: list[ActionParameter]):
    await _ensure_logged_in(page)
    print("\nNavigating to order history")
    await page.goto(f"{BASE_URL}/orders")
    await _visual_pause()


async def view_order_detail_action(page: Page, parameters: list[ActionParameter]):
    await _ensure_logged_in(page)
    print("\nOpening first order detail")
    await page.goto(f"{BASE_URL}/orders")
    await page.locator("a").filter(has_text=re.compile(r"Order #")).first.click()


async def reorder_action(page: Page, parameters: list[ActionParameter]):
    await _ensure_logged_in(page)
    if "/orders/" not in page.url:
        await page.goto(f"{BASE_URL}/orders")
        await page.locator("a").filter(has_text=re.compile(r"Order #")).first.click()
    print("\nClicking reorder")
    await page.get_by_role("button", name="Reorder").click()
    await page.wait_for_url(f"{BASE_URL}/cart")
    await _visual_pause()

# -----------------------------------------------
# Profile Actions
# -----------------------------------------------

async def view_profile_action(page: Page, parameters: list[ActionParameter]):
    await _ensure_logged_in(page)
    print("\nNavigating to profile")
    await page.goto(f"{BASE_URL}/profile")
    await _visual_pause()


async def update_profile_address_action(page: Page, parameters: list[ActionParameter]):
    await _ensure_logged_in(page)
    address_type = _get_param(parameters, "address_type", "valid")

    print(f"\nUpdating profile address: {address_type}")
    await page.goto(f"{BASE_URL}/profile")
    if address_type == "valid":
        await page.get_by_placeholder("123 Main Street").fill("789 Pine Street")
        await page.get_by_placeholder("Apt 4B").fill("")
        await page.get_by_placeholder("New York").fill("Chicago")
        await page.get_by_placeholder("10001").fill("60601")
        await page.get_by_placeholder("(555) 123-4567").fill("(555) 111-2222")
    await page.get_by_role("button", name="Save Address").click()
    await _visual_pause()


# -----------------------------------------------
# Idempotency State Checks
# -----------------------------------------------
async def check_item_in_cart(page: Page) -> bool:
    await page.goto(f"{BASE_URL}/cart")
    await page.wait_for_timeout(1000)
    return await page.locator("div.rounded-2xl.border.overflow-hidden").count() > 0


async def check_order_confirmation(page: Page) -> bool:
    return "/orders" in page.url


async def check_item_not_in_cart(page: Page) -> bool:
    await page.goto(f"{BASE_URL}/cart")
    await page.wait_for_timeout(1000)
    return await page.locator("div.rounded-2xl.border.overflow-hidden").count() == 0


IDEMPOTENCY_STATE_CHECKS = {
    "add_item_to_cart": check_item_in_cart,
    "quick_add_item": check_item_in_cart,
    "customize_and_add_item": check_item_in_cart,
    "place_order": check_order_confirmation,
    "reorder": check_item_in_cart,
    "remove_cart_item": check_item_not_in_cart
}