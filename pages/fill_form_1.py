from playwright.sync_api import expect
from datetime import datetime

class FillForm1:
    def __init__(self, page):
        self.page = page

    def add_data(self):
        self.page.get_by_role("button", name="Add Data").click()

        entity_input = self.page.get_by_placeholder("Select Entity")
        entity_input.wait_for(state="visible", timeout=15000)
        entity_input.fill("Win1 Child 1")
        entity_input.press("Enter")

        date_input = self.page.locator("#cdk-accordion-child-0 app-date-picker input[placeholder='Select date']")
        date_input.wait_for(state="visible", timeout=5000)
        today_date = datetime.today().strftime("%Y-%m-%d")
        date_input.fill(today_date)

        emission_input = self.page.get_by_placeholder("Select Emission Source")
        emission_input.wait_for(state="visible", timeout=5000)
        emission_input.fill("scope 1 | Bioenergy | Renewable_source")
        emission_input.press("Enter")
        self._close_overlay_if_present()

        quantity_input = self.page.locator("#cdk-accordion-child-0 app-input-field[placeholder='Enter Quantity Consumed'] input")
        quantity_input.wait_for(state="visible", timeout=5000)
        quantity_input.fill("2000")

        save_button = self.page.get_by_role("button", name="Save Entry")
        save_button.wait_for(state="visible", timeout=10000)
        if not save_button.is_visible():
            save_button.scroll_into_view_if_needed()
        self._click_save_button(save_button)
        self._confirm_duplicate_save_if_needed()

        # Use wildcard accordion ID + text filter instead of brittle absolute XPath.
        # div[9] breaks when the DOM order changes; filtering by the expected value is position-independent.
        emission_locator = self.page.locator(
            "[id^='cdk-accordion-child-'] > div > dl > div > dt"
        ).filter(has_text="0.0234")
        emission_locator.wait_for(state="visible", timeout=15000)
        expect(emission_locator).to_have_text("0.0234")

        return {
            "entity": "Win1 Child 1",
            "date": today_date,
            "quantity": "2000",
        }

    def _click_save_button(self, button):
        try:
            button.click(timeout=5000)
        except Exception:
            button.click(force=True, timeout=5000)

    def _close_overlay_if_present(self):
        overlay = self.page.locator(".cdk-overlay-backdrop-showing, .cdk-overlay-backdrop")
        if overlay.count() > 0:
            self.page.keyboard.press("Escape")
            self.page.wait_for_timeout(300)

    def _confirm_duplicate_save_if_needed(self):
        duplicate_save = self.page.locator(
            "xpath=//mat-dialog-container//app-generic-dialog//button[normalize-space(.)='Save']"
        )
        try:
            duplicate_save.wait_for(state="visible", timeout=5000)
            duplicate_save.click(timeout=5000)
        except Exception:
            return
