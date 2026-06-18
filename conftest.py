import os
import logging
import pytest
import allure
from dotenv import load_dotenv
from playwright.sync_api import sync_playwright

load_dotenv()

from pages.login_page import LoginPage
from pages.fill_form import FillForm
from pages.fill_form_1 import FillForm1
from pages.logout import LogoutPage
from config.config import BASE_URL, LOGIN_USERNAME, LOGIN_PASSWORD

logger = logging.getLogger(__name__)


# ── Browser fixtures ──────────────────────────────────────────────────────────

@pytest.fixture(scope="session")
def browser_instance():
    """Launch browser once per test session."""
    with sync_playwright() as p:
        browser = p.chromium.launch(
            headless=False,
            args=["--enable-experimental-web-platform-features"],
        )
        yield browser
        browser.close()


@pytest.fixture
def browser_context(browser_instance):
    """Fresh browser context (cookies, localStorage) per test."""
    context = browser_instance.new_context()
    yield context
    context.close()


@pytest.fixture
def page(request, browser_context):
    """
    Fresh page per test.
    Teardown: saves a full-page PNG to screenshots/ and attaches it to Allure.
    """
    page = browser_context.new_page()
    yield page

    os.makedirs("screenshots", exist_ok=True)
    screenshot_path = f"screenshots/{request.node.name}.png"
    try:
        page.screenshot(path=screenshot_path, full_page=True)
        print(f"\nScreenshot saved to {screenshot_path}")
    except Exception as exc:
        print(f"\nFailed to take screenshot: {exc}")

    try:
        with open(screenshot_path, "rb") as f:
            allure.attach(
                f.read(),
                name=f"Screenshot – {request.node.name}",
                attachment_type=allure.attachment_type.PNG,
            )
    except Exception as exc:
        print(f"\nFailed to attach screenshot to Allure: {exc}")

    page.close()


# ── AI client fixture ─────────────────────────────────────────────────────────

@pytest.fixture(scope="session")
def ai_client():
    """
    Shared Anthropic client for tests that need AI features directly.
    Skips gracefully when ANTHROPIC_API_KEY is not set so non-AI tests
    are never blocked by a missing key.
    """
    if not os.getenv("ANTHROPIC_API_KEY"):
        pytest.skip("ANTHROPIC_API_KEY not set — AI features unavailable")
    from ai_services.ai_client import get_client
    return get_client()


# ── Hooks ─────────────────────────────────────────────────────────────────────

@pytest.hookimpl(tryfirst=True, hookwrapper=True)
def pytest_runtest_makereport(item, call):
    """
    Runs around every test phase.
    On failure of the 'call' phase:
      1. Captures a failure screenshot and attaches it to Allure.
      2. Runs AI root-cause analysis (non-blocking — never affects pass/fail).
    """
    outcome = yield
    rep = outcome.get_result()

    if rep.when != "call" or not rep.failed:
        return

    pg = item.funcargs.get("page")
    screenshot_path = None

    # 1. Failure screenshot
    if pg:
        try:
            screenshot_bytes = pg.screenshot(full_page=True)
            allure.attach(
                screenshot_bytes,
                name=f"FAILURE – {item.name}",
                attachment_type=allure.attachment_type.PNG,
            )
            os.makedirs("screenshots", exist_ok=True)
            screenshot_path = f"screenshots/FAIL_{item.name}.png"
            with open(screenshot_path, "wb") as fh:
                fh.write(screenshot_bytes)
        except Exception as exc:
            print(f"\n[conftest] Failed to capture failure screenshot: {exc}")

    # 2. AI root-cause analysis (only when API key is available)
    if os.getenv("ANTHROPIC_API_KEY"):
        try:
            import traceback as tb
            from ai_services.rca_analyzer import analyze_failure, format_for_report

            error_msg = str(rep.longrepr)[:800] if rep.longrepr else "Unknown error"
            stack = tb.format_exc()

            rca = analyze_failure(
                test_name=item.name,
                error_message=error_msg,
                stack_trace=stack,
                screenshot_path=screenshot_path,
            )
            rca_text = format_for_report(rca)
            allure.attach(
                rca_text,
                name="AI Root-Cause Analysis",
                attachment_type=allure.attachment_type.TEXT,
            )
            print(f"\n[RCA] {rca_text}")
        except Exception as exc:
            print(f"\n[RCA] Analysis failed (non-fatal): {exc}")


@pytest.hookimpl
def pytest_sessionfinish(session, exitstatus):
    """Print a self-healing locator report at the end of the session."""
    try:
        from ai_services.locator_healer import get_heal_log
        heal_log = get_heal_log()
        if heal_log:
            print(f"\n\n{'=' * 60}")
            print(f"SELF-HEALING LOCATOR REPORT  ({len(heal_log)} event(s))")
            print("These selectors drifted and were auto-healed this run.")
            print("Update the page objects to use the replacement selectors.")
            print("=" * 60)
            for entry in heal_log:
                print(f"\n  [{entry['method'].upper()}] {entry['label']}")
                print(f"    OLD : {entry['original']}")
                print(f"    NEW : {entry['replacement']}")
            print()
    except ImportError:
        pass


# ── Page object fixtures ──────────────────────────────────────────────────────

@pytest.fixture
def login_page(page):
    """Navigate to the login URL and return a LoginPage instance."""
    lp = LoginPage(page)
    lp.navigate(BASE_URL)
    return lp


@pytest.fixture
def fill_form(login_page):
    """Log in and return a FillForm instance."""
    login_page.login(LOGIN_USERNAME, LOGIN_PASSWORD)
    return FillForm(login_page.page)


@pytest.fixture
def formula_check_page(fill_form):
    """Add form data and return a FormulaCheckPage for verification."""
    entered_data = fill_form.add_data()
    from pages.formula_check import FormulaCheckPage
    return FormulaCheckPage(fill_form.page, entered_data)


@pytest.fixture
def fill_form_1(login_page):
    """Log in and return a FillForm1 instance."""
    login_page.login(LOGIN_USERNAME, LOGIN_PASSWORD)
    return FillForm1(login_page.page)


@pytest.fixture
def logout_page(login_page):
    """Return a LogoutPage sharing the same page as login_page."""
    return LogoutPage(login_page.page)
