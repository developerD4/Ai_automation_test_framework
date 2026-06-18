"""
Central AI client — the only entry point for all AI calls in the framework.
Routes each call to the provider configured for its touchpoint.

Touchpoint → provider mapping (FR-7: controlled via env vars):
  AI_PROVIDER_GENERATION  default=gemini     (bulk test script generation)
  AI_PROVIDER_HEALING     default=groq       (real-time locator healing)
  AI_PROVIDER_RCA         default=anthropic  (quality-sensitive failure analysis)
  AI_PROVIDER_DATA        default=gemini     (edge-case data generation)

No code outside this module or the providers/ package may import a provider SDK directly (FR-2).
"""
import os
import time
import logging
from datetime import datetime, timezone
from typing import Optional
from dotenv import load_dotenv

load_dotenv()  # must run before any os.getenv() call

logger = logging.getLogger(__name__)

# ── Touchpoint → provider name (all overridable via env) ─────────────────────
_TOUCHPOINT_MAP: dict[str, str] = {
    "generation": os.getenv("AI_PROVIDER_GENERATION", "groq"),
    "healing":    os.getenv("AI_PROVIDER_HEALING",    "groq"),
    "rca":        os.getenv("AI_PROVIDER_RCA",        "ollama"),
    "data":       os.getenv("AI_PROVIDER_DATA",       "groq"),
}

# ── Provider class registry ───────────────────────────────────────────────────
_REGISTRY: dict[str, str] = {
    "anthropic": "ai_services.providers.anthropic_provider.AnthropicProvider",
    "gemini":    "ai_services.providers.gemini_provider.GeminiProvider",
    "groq":      "ai_services.providers.groq_provider.GroqProvider",
    "ollama":    "ai_services.providers.ollama_provider.OllamaProvider",
}

_instances: dict[str, object] = {}

# ── Usage log (FR-8) ─────────────────────────────────────────────────────────
_usage_log: list[dict] = []


def _get_provider(name: str):
    """Lazy-load and cache provider instances."""
    if name not in _instances:
        class_path = _REGISTRY.get(name)
        if not class_path:
            raise ValueError(
                f"Unknown provider '{name}'. "
                f"Valid options: {list(_REGISTRY)}. "
                f"Set AI_PROVIDER_<TOUCHPOINT>=<name> in .env to override."
            )
        module_path, class_name = class_path.rsplit(".", 1)
        import importlib
        module = importlib.import_module(module_path)
        _instances[name] = getattr(module, class_name)()
        logger.info("[AI] Initialized provider: %s", name)
    return _instances[name]


def complete(
    prompt: str,
    system: str = "You are a QA automation expert.",
    touchpoint: str = "generation",
    max_tokens: int = 2048,
    retries: int = 3,
) -> str:
    """
    Route a completion to the provider configured for this touchpoint.
    Retries with exponential backoff on rate-limit errors (FR-6).
    Quota-related failures are logged distinctly from test failures (NFR-4).
    """
    provider_name = _TOUCHPOINT_MAP.get(touchpoint, "gemini")

    last_exc: Optional[Exception] = None
    for attempt in range(retries):
        try:
            provider = _get_provider(provider_name)
            t0 = time.monotonic()
            # Pass touchpoint so providers that support multi-model can pick the right one
            import inspect
            sig = inspect.signature(provider.complete)
            if "touchpoint" in sig.parameters:
                result = provider.complete(prompt, system=system, max_tokens=max_tokens, touchpoint=touchpoint)
            else:
                result = provider.complete(prompt, system=system, max_tokens=max_tokens)
            elapsed = time.monotonic() - t0

            _record_usage(touchpoint, provider_name, prompt, elapsed)
            return result

        except Exception as exc:
            last_exc = exc
            exc_str = str(exc).lower()
            is_rate_limit = any(kw in exc_str for kw in ("rate", "quota", "429", "limit"))

            if is_rate_limit and attempt < retries - 1:
                wait = 2 ** (attempt + 1)
                logger.warning(
                    "[AI][QUOTA] Rate limit on provider=%s touchpoint=%s "
                    "(attempt %d/%d). Backing off %ds. "
                    "This is a provider quota issue, not a test failure.",
                    provider_name, touchpoint, attempt + 1, retries, wait,
                )
                time.sleep(wait)
            else:
                raise

    raise RuntimeError(
        f"[AI] All {retries} attempts exhausted for touchpoint={touchpoint} "
        f"provider={provider_name}: {last_exc}"
    )


# ── Usage reporting (FR-8) ────────────────────────────────────────────────────

def _record_usage(touchpoint: str, provider: str, prompt: str, elapsed_s: float):
    approx_tokens = len(prompt.split())
    entry = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "touchpoint": touchpoint,
        "provider": provider,
        "approx_input_tokens": approx_tokens,
        "elapsed_s": round(elapsed_s, 3),
    }
    _usage_log.append(entry)
    logger.info(
        "[AI] touchpoint=%-12s provider=%-10s ~%d tokens %.2fs",
        touchpoint, provider, approx_tokens, elapsed_s,
    )


def get_usage_log() -> list[dict]:
    """Return all AI call records for cost monitoring and audit."""
    return list(_usage_log)


def print_usage_summary():
    """Print a per-provider usage summary to stdout (useful at session end)."""
    if not _usage_log:
        return
    from collections import defaultdict
    totals: dict[str, dict] = defaultdict(lambda: {"calls": 0, "tokens": 0, "elapsed_s": 0.0})
    for entry in _usage_log:
        key = f"{entry['provider']} ({entry['touchpoint']})"
        totals[key]["calls"] += 1
        totals[key]["tokens"] += entry["approx_input_tokens"]
        totals[key]["elapsed_s"] += entry["elapsed_s"]

    print("\n" + "=" * 60)
    print("AI USAGE SUMMARY (approximate — input tokens only)")
    print("=" * 60)
    for key, data in sorted(totals.items()):
        print(f"  {key:<35}  calls={data['calls']:>4}  "
              f"~tokens={data['tokens']:>6}  elapsed={data['elapsed_s']:.1f}s")
    print()


# ── Backward-compat shim: get_client() ───────────────────────────────────────
# Older code that called ai_client.get_client() can still do so.
def get_client():
    """Return the default provider instance (anthropic). Use complete() instead."""
    return _get_provider("anthropic")
