"""
AI-powered root-cause analysis for test failures.
Routes through touchpoint="rca" — defaults to Anthropic Claude (quality-sensitive).

Classifies each failure and produces a plain-English summary for Allure
attachment or Slack/Teams notification.

Never raises — analyzer errors are captured in the result dict so the
reporting pipeline is never blocked (NFR-4).
"""
from typing import Optional
import ai_services.ai_client as ai_client

_SYSTEM = """You are a senior QA automation engineer. Analyze a Playwright/pytest test failure
and classify its root cause into exactly one of these categories:

PRODUCT_BUG       — The application behaved differently from what the test expected.
SCRIPT_ISSUE      — The test code is wrong: bad assertion, incorrect selector, logic error.
ENVIRONMENT_ISSUE — Infrastructure/data problem: timeout, missing data, service unavailable.
LOCATOR_DRIFT     — A UI selector changed (class rename, DOM restructure) without POM update.

Respond in this EXACT format (no extra text):
CATEGORY: <one of the four above>
CONFIDENCE: <HIGH | MEDIUM | LOW>
SUMMARY: <1-2 sentences explaining what likely happened>
RECOMMENDATION: <1 sentence on the immediate next action>
"""


def analyze_failure(
    test_name: str,
    error_message: str,
    stack_trace: str,
    screenshot_path: Optional[str] = None,
) -> dict:
    """
    Analyze a failure and return a dict with:
    category, confidence, summary, recommendation, raw.
    """
    try:
        prompt = (
            f"Test: {test_name}\n\n"
            f"Error message:\n{error_message[:800]}\n\n"
            f"Stack trace (last 3000 chars):\n{stack_trace[-3000:]}"
        )
        if screenshot_path:
            prompt += f"\n\nScreenshot saved to: {screenshot_path}"

        # touchpoint="rca" routes to Anthropic by default (quality over cost)
        raw = ai_client.complete(prompt, system=_SYSTEM, touchpoint="rca", max_tokens=512)
        return {**_parse(raw), "raw": raw}

    except Exception as exc:
        return {
            "category": "UNKNOWN",
            "confidence": "N/A",
            "summary": f"RCA analysis failed: {exc}",
            "recommendation": "Check provider API keys and network connectivity.",
            "raw": "",
        }


def format_for_report(rca: dict) -> str:
    return (
        f"Category    : {rca['category']} (confidence: {rca['confidence']})\n"
        f"Summary     : {rca['summary']}\n"
        f"Recommended : {rca['recommendation']}"
    )


def _parse(raw: str) -> dict:
    result = {"category": "UNKNOWN", "confidence": "LOW", "summary": raw[:200], "recommendation": ""}
    for line in raw.splitlines():
        if line.startswith("CATEGORY:"):
            result["category"] = line.split(":", 1)[1].strip()
        elif line.startswith("CONFIDENCE:"):
            result["confidence"] = line.split(":", 1)[1].strip()
        elif line.startswith("SUMMARY:"):
            result["summary"] = line.split(":", 1)[1].strip()
        elif line.startswith("RECOMMENDATION:"):
            result["recommendation"] = line.split(":", 1)[1].strip()
    return result
