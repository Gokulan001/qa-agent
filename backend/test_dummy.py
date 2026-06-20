from playwright.sync_api import Page, sync_playwright
from app.actions.flavorjet import add_item_to_cart_action, login_action, signup_action
from app.models.schemas import ActionParameter


def test_signup():
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=False)
        page = browser.new_page()

        signup_action(
            page=page,
            parameters=[
                ActionParameter(
                    key="account_type",
                    value="valid"
                )
            ]
        )

        page.wait_for_timeout(5000)

        browser.close()

# def test_add_to_cart():
#     with sync_playwright() as p:
#         browser = p.chromium.launch(headless=False)
#         page = browser.new_page()

#         login_action(page=page, parameters=[ActionParameter(key="account_type", value="valid")])
        
#         add_item_to_cart_action(page=page, parameters=[ActionParameter(key="item_name", value="Shrimp cocktail")])

#         page.wait_for_timeout(5000)
#         browser.close()

