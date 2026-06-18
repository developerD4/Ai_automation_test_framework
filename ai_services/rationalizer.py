"""
Agent 2 — Test spec rationalization: classify, deduplicate, and filter.

Takes raw specs (from Agent 1 or existing test_specs/) and produces a
rationalized output where every spec has a category, duplicates are flagged,
and specs in the 'retired' or 'manual-only' categories are separated from
the automatable backlog.

Category assignment uses a rule-based classifier first (free, instant).
For specs with ambiguous categories, an AI call can be requested explicitly.
Deduplication uses the local embedding model (zero API cost).
"""
import logging
import re
from pathlib import Path
from typing import Optional

import yaml
import ai_services.ai_client as ai_client
from ai_services.deduplicator import deduplicate_specs

logger = logging.getLogger(__name__)

# ── Rule-based category keywords ─────────────────────────────────────────────
_REQUIRED_KEYWORDS = [
    "login", "logout", "authentication", "password", "security", "compliance",
    "regulation", "mandatory", "audit", "permission", "access control",
]
_IMPORTANT_KEYWORDS = [
    "save", "submit", "create", "update", "delete", "emission", "calculation",
    "formula", "report", "dashboard", "export", "critical", "core",
]
_INDUSTRY_STANDARD_KEYWORDS = [
    "accessibility", "wcag", "aria", "performance", "header", "ssl", "https",
    "404", "error page", "load time",
]
_USEFUL_KEYWORDS = [
    "filter", "sort", "search", "pagination", "tooltip", "message", "label",
    "dropdown", "modal",
]
_MANUAL_KEYWORDS = [
    "visual", "design", "aesthetic", "layout", "colour", "color", "font",
    "exploratory", "usability", "ux review", "subjective",
]
_RETIRED_KEYWORDS = [
    "deprecated", "removed", "obsolete", "no longer", "retired", "not applicable",
]


def _classify_by_rules(spec: dict) -> Optional[str]:
    """Return a category string based on keyword matching, or None if ambiguous."""
    text = " ".join([
        spec.get("title", ""),
        spec.get("description", ""),
        spec.get("expected_result", ""),
        spec.get("module", ""),
        " ".join(spec.get("tags", [])),
    ]).lower()

    if any(kw in text for kw in _RETIRED_KEYWORDS):
        return "retired"
    if any(kw in text for kw in _MANUAL_KEYWORDS):
        return "manual-only"
    if any(kw in text for kw in _REQUIRED_KEYWORDS):
        return "required"
    if any(kw in text for kw in _IMPORTANT_KEYWORDS):
        return "important"
    if any(kw in text for kw in _INDUSTRY_STANDARD_KEYWORDS):
        return "industry-standard"
    if any(kw in text for kw in _USEFUL_KEYWORDS):
        return "useful"
    return None  # ambiguous — needs AI classification


_AI_SYSTEM = """You are a QA rationalization expert. Classify a test spec into exactly one category:

required          — mandated by regulation, compliance, or security policy
important         — high-revenue / high-risk user journey; deterministic outcome
industry-standard — baseline QA hygiene (accessibility, security headers, performance)
useful            — adds confidence but not tied to revenue or compliance
manual-only       — requires subjective human judgment (visual, UX, exploratory)
hybrid            — automatable steps but a human checkpoint is required mid-flow
retired           — redundant, covered elsewhere, or no longer relevant

Reply with ONLY the category name. No explanation."""


def _classify_by_ai(spec: dict) -> str:
    """Use AI (Gemini via generation touchpoint) to classify an ambiguous spec."""
    prompt = (
        f"Title: {spec.get('title')}\n"
        f"Module: {spec.get('module')}\n"
        f"Description: {spec.get('description', '')}\n"
        f"Steps: {spec.get('steps', [])}\n"
        f"Expected result: {spec.get('expected_result', '')}"
    )
    try:
        result = ai_client.complete(
            prompt, system=_AI_SYSTEM, touchpoint="generation", max_tokens=16
        ).strip().lower()
        # Normalise response to known categories
        known = {"required", "important", "industry-standard", "useful", "manual-only", "hybrid", "retired"}
        if result in known:
            return result
        # Partial match fallback
        for cat in known:
            if cat in result:
                return cat
        return "useful"  # safe default if AI response is garbled
    except Exception as exc:
        logger.warning("[RATIONALIZE] AI classification failed for '%s': %s", spec.get("id"), exc)
        return "useful"


def rationalize_specs(
    specs: list[dict],
    use_ai_for_ambiguous: bool = True,
    dedup_threshold: float = 0.92,
) -> dict:
    """
    Classify and deduplicate a list of specs.

    Returns:
        {
            "automatable": list[dict],   # required + important + industry-standard + useful + hybrid
            "manual_only": list[dict],   # manual-only
            "retired":     list[dict],   # retired / redundant
            "duplicates":  list[tuple],  # (id_a, id_b, score)
            "removed_ids": list[str],    # IDs deduplicated away
        }
    """
    # Step 1: assign categories to specs that don't have one
    for spec in specs:
        if not spec.get("category"):
            category = _classify_by_rules(spec)
            if category is None and use_ai_for_ambiguous:
                category = _classify_by_ai(spec)
                logger.info("[RATIONALIZE] AI classified '%s' → %s", spec.get("id"), category)
            spec["category"] = category or "useful"

    # Step 2: deduplicate
    dedup_result = deduplicate_specs(specs, threshold=dedup_threshold)
    unique_specs = dedup_result["unique"]

    # Step 3: partition
    automatable_cats = {"required", "important", "industry-standard", "useful", "hybrid"}
    automatable, manual_only, retired = [], [], []

    for spec in unique_specs:
        cat = spec.get("category", "useful")
        if cat == "manual-only":
            manual_only.append(spec)
        elif cat == "retired":
            retired.append(spec)
        else:
            automatable.append(spec)

    # Order automatable by priority: required → important → industry-standard → useful → hybrid
    _ORDER = {"required": 0, "important": 1, "industry-standard": 2, "useful": 3, "hybrid": 4}
    automatable.sort(key=lambda s: _ORDER.get(s.get("category", "useful"), 99))

    logger.info(
        "[RATIONALIZE] Results: %d automatable, %d manual-only, %d retired, "
        "%d duplicate pairs, %d removed.",
        len(automatable), len(manual_only), len(retired),
        len(dedup_result["duplicates"]), len(dedup_result["removed"]),
    )

    return {
        "automatable": automatable,
        "manual_only": manual_only,
        "retired": retired,
        "duplicates": dedup_result["duplicates"],
        "removed_ids": dedup_result["removed"],
    }


def rationalize_specs_dir(
    specs_dir: str | Path,
    output_dir: Optional[str | Path] = None,
    use_ai_for_ambiguous: bool = True,
) -> dict:
    """
    Load all YAML specs from a directory, rationalize, and optionally write output.
    If output_dir is given, writes rationalized_automatable.yaml and
    rationalized_report.yaml there.
    """
    specs_dir = Path(specs_dir)
    all_specs = []
    for yaml_file in sorted(specs_dir.glob("*.yaml")):
        if yaml_file.name.startswith("rationalized"):
            continue
        for spec in yaml.safe_load_all(yaml_file.read_text(encoding="utf-8")):
            if spec and isinstance(spec, dict) and "id" in spec:
                all_specs.append(spec)

    result = rationalize_specs(all_specs, use_ai_for_ambiguous=use_ai_for_ambiguous)

    if output_dir:
        output_dir = Path(output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)

        auto_file = output_dir / "rationalized_automatable.yaml"
        with auto_file.open("w", encoding="utf-8") as fh:
            for spec in result["automatable"]:
                yaml.dump(spec, fh, default_flow_style=False, allow_unicode=True)
                fh.write("---\n")

        report_file = output_dir / "rationalized_report.yaml"
        # Convert tuples to lists — yaml.safe_dump cannot serialise Python tuples
        safe_duplicates = [list(t) for t in result["duplicates"]]
        report = {
            "summary": {
                "total_input": len(all_specs),
                "automatable": len(result["automatable"]),
                "manual_only": len(result["manual_only"]),
                "retired": len(result["retired"]),
                "duplicate_pairs": len(result["duplicates"]),
                "removed_duplicates": len(result["removed_ids"]),
            },
            "duplicate_pairs": safe_duplicates,
            "removed_ids": result["removed_ids"],
            "manual_only_ids": [s["id"] for s in result["manual_only"]],
            "retired_ids": [s["id"] for s in result["retired"]],
        }
        report_file.write_text(
            yaml.dump(report, default_flow_style=False, allow_unicode=True),
            encoding="utf-8",
        )
        logger.info("[RATIONALIZE] Written: %s, %s", auto_file.name, report_file.name)

    return result
