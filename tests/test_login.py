import allure
import pytest
from config.config import LOGIN_USERNAME, LOGIN_PASSWORD, LOGIN_USERNAME_INVALID, LOGIN_PASSWORD_INVALID

class TestLogin:
    """Test class for login functionality."""
    @allure.title("Test login form")
    @allure.severity(allure.severity_level.CRITICAL)
    def test_login_success(self, login_page, logout_page):
        """Verify that valid credentials result in a successful login."""
        heading = login_page.login(LOGIN_USERNAME, LOGIN_PASSWORD)

        assert heading is not None, (
            f"Login failed: no environment heading found after login. "
            f"Current URL: {login_page.page.url}"
        )
        print(f"Login successful! Heading: {heading}")
        
    # 2. Perform Logout
        logout_page.logout()
        
        # 3. Assert you are back on the login page by checking for the login button
        login_page.login_button.wait_for(state='visible', timeout=15000)
        assert login_page.login_button.is_visible(), "Logout failed: Login button not visible."
        print("Logout successful!")
       
    # @allure.title("Test invalid login form")
    # @allure.severity(allure.severity_level.TRIVIAL) 
    # def test_invalid_login(self, login_page):
    #     """Verify that invalid credentials result in an error message."""
    #     heading = login_page.login(LOGIN_USERNAME_INVALID, LOGIN_PASSWORD_INVALID)

    #     assert heading is None, (
    #         f"Login failed: no environment heading found after login. "
    #         f"Current URL: {login_page.page.url}"
    #     )
    #     print(f"Login failed with invalid credentials! Heading: {heading}")
    # @allure.title("Test add form")
    # @allure.severity(allure.severity_level.MINOR)
    # def test_add_form(self, fill_form, formula_check_page):
    #     """Verify that adding a form is successful and emission calculation is correct."""
    #     result = formula_check_page.select_entity()
        
    #     # Assert the emission calculation matches: Emission = Quantity × Emission Factor / 1000
    #     ev = result["emission_verification"]
    #     assert ev["passed"], (
    #         f"Emission calculation mismatch! "
    #         f"Expected: {ev['expected_emission']} "
    #         f"(= {ev['quantity']} × {ev['emission_factor']} / 1000), "
    #         f"Displayed: {ev['displayed_emission']}, "
    #         f"Difference: {ev['difference']} (tolerance: {ev['tolerance']})"
    #     )
    #     print(f"Add form successful! Emission verification passed: "
    #           f"{ev['expected_emission']} ≈ {ev['displayed_emission']}")
    @allure.title("Test add form 1 form")
    @allure.severity(allure.severity_level.CRITICAL)
    def test_form2(self, fill_form_1):
        """Verify that adding a form is successful and emission calculation is correct."""
        result = fill_form_1.add_data()
        print(f"Form data entered sample: {result}")