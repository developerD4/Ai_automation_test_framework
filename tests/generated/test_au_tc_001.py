# AUTO-GENERATED — review before merging into tests/
# Spec ID : AU_TC_001
# Category: required
# Title   : Test case AU_TC_001
import allure
import pytest

import allure
import pytest

@allure.title("AU_TC_001: Test the '+ Start New Audit' button functionality")
@allure.severity("medium")
def test_click_start_new_audit_button(login_page, page):
    # Log in to the application
    login_page.login()

    # Click on the 'Admin' module from the navigation menu
    page.click("#admin-module")

    # Click on the 'Manage Audit' sub-module
    page.click("#manage-audit-sub-module")

    # Click the '+ Start New Audit' button
    start_new_audit_button = page.query_selector("#start-new-audit-button")
    start_new_audit_button.click()

    # The Audit creation form should be displayed to the user
    audit_creation_form = page.query_selector("#audit-creation-form")
    assert audit_creation_form.is_visible(), "Audit creation form is not visible"
    assert audit_creation_form.is_enabled(), "Audit creation form is not enabled"
