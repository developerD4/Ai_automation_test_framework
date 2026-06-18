"""
Test data generation.
Standard realistic data via Faker (no API cost).
Domain-specific edge cases via AI — routes to touchpoint="data" (Gemini by default).

Always seed when you need reproducible runs:
    from ai_services.data_generator import fake
    fake.seed_instance(42)
"""
import json
from faker import Faker
import ai_services.ai_client as ai_client

fake = Faker()


# ── Standard data helpers (Faker — zero API cost) ─────────────────────────────

def user_profile() -> dict:
    return {
        "name": fake.name(),
        "email": fake.email(),
        "phone": fake.phone_number(),
        "company": fake.company(),
        "address": fake.address(),
    }


def emission_quantity(scenario: str = "normal") -> int:
    return {
        "normal":        fake.random_int(min=1000, max=9999),
        "zero":          0,
        "boundary_low":  1,
        "boundary_high": 99999,
        "large":         fake.random_int(min=100000, max=999999),
        "negative":      -1,
    }.get(scenario, fake.random_int(min=1, max=9999))


def date_values(scenario: str = "today") -> str:
    from datetime import datetime, timedelta
    today = datetime.today()
    return {
        "today":     today.strftime("%Y-%m-%d"),
        "yesterday": (today - timedelta(days=1)).strftime("%Y-%m-%d"),
        "future":    (today + timedelta(days=30)).strftime("%Y-%m-%d"),
        "far_past":  "2000-01-01",
        "invalid":   "99-99-9999",
    }.get(scenario, today.strftime("%Y-%m-%d"))


# ── AI-assisted edge cases (Gemini free tier via touchpoint="data") ──────────

def ai_edge_cases(field_description: str, count: int = 5) -> list[str]:
    """
    Generate domain-specific edge-case test inputs for a described form field.

    Example:
        values = ai_edge_cases("CO2 emission quantity in metric tonnes", count=6)
    """
    prompt = (
        f"Generate {count} edge-case test input values for a form field:\n"
        f"  '{field_description}'\n\n"
        f"Include: boundary values, invalid/malformed inputs, locale-specific "
        f"formats, empty/whitespace, and extreme numbers where relevant.\n\n"
        f"Return ONLY a JSON array of strings. No explanation, no markdown."
    )
    try:
        raw = ai_client.complete(prompt, touchpoint="data", max_tokens=300)
        start = raw.index("[")
        end = raw.rindex("]") + 1
        return json.loads(raw[start:end])
    except Exception as exc:
        return [f"<generation_failed: {exc}>"]
