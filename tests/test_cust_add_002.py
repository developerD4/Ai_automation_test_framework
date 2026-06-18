# AUTO-GENERATED — review before merging into tests/
# Spec ID : CUST_ADD_002
# Category: useful
# Title   : Test case CUST_ADD_002
import allure
from pages import fill_form_1

import allure
import pytest

@allure.title("Test case CUST_ADD_002: No Customer Added")
@allure.severity(allure.severity_level.MINOR)
def test_open_customer_list(page, login_page, fill_form_1):
    login_page.login()
    fill_form_1.open()
    page.click("#open-customer-list-button")
    message = page.query_selector("#customer-list-message").text_content()
    assert message == "No Customer Added", f"Expected 'No Customer Added' but found '{message}'"
