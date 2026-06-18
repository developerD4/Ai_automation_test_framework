"""
Base class for all Page Object classes in the Onlygood automation framework.

Provides:
  - healing_locator()  — returns a HealingLocator that falls back to
                         alternative strategies when the primary selector fails
  - safe_click()       — force-click fallback if normal click is intercepted
  - wait_for_nav()     — convenience wrapper for load-state waits
"""
import logging
from typing import Optional

from ai_services.locator_healer import HealingLocator

logger = logging.getLogger(__name__)


class BasePage:

    def __init__(self, page):
        self.page = page

    def healing_locator(
        self,
        primary: str,
        fallbacks: Optional[list] = None,
        label: str = "",
    ) -> HealingLocator:
        """
        Return a HealingLocator for an element likely to change over time.
        Prefer this over page.locator() for selectors that use internal IDs
        or deeply nested CSS paths that break on minor UI refactors.

        Example:
            self.save_btn = self.healing_locator(
                "button.save-entry",
                fallbacks=["button[name='Save Entry']"],
                label="Save Entry button",
            )
        """
        return HealingLocator(self.page, primary, fallbacks=fallbacks, label=label)

    def safe_click(self, locator, force: bool = False):
        """Click with a force fallback if a click-intercepted error occurs."""
        try:
            locator.click(timeout=5000)
        except Exception:
            logger.debug("safe_click: retrying with force=True")
            locator.click(force=True, timeout=5000)

    def wait_for_nav(self, state: str = "load", timeout: int = 10000):
        self.page.wait_for_load_state(state, timeout=timeout)
