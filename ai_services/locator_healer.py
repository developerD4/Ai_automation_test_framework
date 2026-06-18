"""
Self-healing locator wrapper for Playwright elements.

Strategy order (cheapest → most expensive):
  1. Primary CSS/XPath selector
  2. Deterministic fallbacks (alt text, ARIA role, label text)
  3. Groq AI suggestion via accessibility tree snapshot (touchpoint="healing")

Every healing event is logged. Silent healing can mask real regressions —
always check the session-end heal report and update page objects accordingly.
"""
import json
import logging
from typing import Optional

import ai_services.ai_client as ai_client

logger = logging.getLogger(__name__)

_HEAL_LOG: list[dict] = []


class HealingLocator:
    """
    Drop-in Playwright locator wrapper with fallback resolution.

    Usage in a page object:
        self.email_input = HealingLocator(
            page, "#email",
            fallbacks=["input[type='email']", "input[name='email']"],
            label="email input",
        )
        self.email_input.fill("user@example.com")
    """

    def __init__(self, page, primary: str, fallbacks: Optional[list] = None, label: str = ""):
        self._page = page
        self._primary = primary
        self._fallbacks = fallbacks or []
        self._label = label or primary
        self._resolved: Optional[str] = None

    # ── Internal resolution ───────────────────────────────────────────────────

    def _resolve(self, timeout: int = 5000):
        if self._resolved:
            return self._page.locator(self._resolved)

        # 1. Try primary
        try:
            loc = self._page.locator(self._primary)
            loc.wait_for(state="attached", timeout=timeout)
            self._resolved = self._primary
            return loc
        except Exception:
            pass

        # 2. Try deterministic fallbacks
        for selector in self._fallbacks:
            try:
                loc = self._page.locator(selector)
                loc.wait_for(state="attached", timeout=timeout)
                self._resolved = selector
                _record_heal(self._label, self._primary, selector, "fallback")
                return loc
            except Exception:
                continue

        # 3. Last resort: AI suggestion (routes to Groq via touchpoint="healing")
        return self._ai_heal(timeout)

    def _ai_heal(self, timeout: int):
        try:
            snapshot = self._page.accessibility.snapshot()
            tree = json.dumps(snapshot, indent=2)[:4000]
            prompt = (
                f"The selector '{self._primary}' for element '{self._label}' no longer matches.\n"
                f"Accessibility tree (truncated to 4000 chars):\n{tree}\n\n"
                f"Return ONLY a valid CSS selector or XPath that identifies this element. "
                f"No explanation, no markdown, just the selector string."
            )
            suggestion = ai_client.complete(
                prompt, touchpoint="healing", max_tokens=128
            ).strip().strip("`\"'")

            loc = self._page.locator(suggestion)
            loc.wait_for(state="attached", timeout=timeout)
            self._resolved = suggestion
            _record_heal(self._label, self._primary, suggestion, "ai")
            return loc
        except Exception as exc:
            raise RuntimeError(
                f"HealingLocator: '{self._label}' not found via primary='{self._primary}', "
                f"fallbacks={self._fallbacks}, or AI. Error: {exc}"
            ) from exc

    # ── Playwright locator proxy ──────────────────────────────────────────────

    def click(self, **kw):
        self._resolve().click(**kw)

    def fill(self, value: str, **kw):
        self._resolve().fill(value, **kw)

    def wait_for(self, **kw):
        self._resolve().wait_for(**kw)

    def inner_text(self) -> str:
        return self._resolve().inner_text()

    def text_content(self) -> Optional[str]:
        return self._resolve().text_content()

    def is_visible(self) -> bool:
        try:
            return self._resolve(timeout=2000).is_visible()
        except Exception:
            return False

    def scroll_into_view_if_needed(self, **kw):
        self._resolve().scroll_into_view_if_needed(**kw)

    def get_attribute(self, name: str) -> Optional[str]:
        return self._resolve().get_attribute(name)

    def first(self):
        return self._resolve().first

    def nth(self, index: int):
        return self._resolve().nth(index)

    def count(self) -> int:
        return self._resolve().count()

    def evaluate(self, expression: str):
        return self._resolve().evaluate(expression)

    def press(self, key: str, **kw):
        self._resolve().press(key, **kw)


# ── Heal log ─────────────────────────────────────────────────────────────────

def _record_heal(label: str, original: str, replacement: str, method: str):
    entry = {"label": label, "original": original, "replacement": replacement, "method": method}
    _HEAL_LOG.append(entry)
    logger.warning(
        "[HEAL][%s] '%s' → '%s' — update the page object locator.",
        method.upper(), original, replacement,
    )


def get_heal_log() -> list[dict]:
    return list(_HEAL_LOG)
