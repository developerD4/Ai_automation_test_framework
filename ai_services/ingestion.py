"""
Agent 1 — Excel test case backlog ingestion.

Reads an Excel file where each row is a manual test case and converts it
into a structured YAML spec that the rest of the pipeline can consume.

Expected Excel columns (case-insensitive, order-independent):
  Test ID / ID          → spec.id
  Title / Name          → spec.title
  Module / Feature      → spec.module
  Priority              → spec.priority
  Preconditions         → spec.preconditions
  Steps / Test Steps    → spec.steps  (newline-separated, numbered or not)
  Expected Result       → spec.expected_result
  Category              → spec.category  (optional; Agent 2 assigns if missing)
  Tags                  → spec.tags  (comma-separated)

Output: one YAML file per module written to output_dir/.
Non-standard column names can be overridden via the column_map argument.
"""
import re
import logging
from pathlib import Path
from typing import Optional

import yaml

logger = logging.getLogger(__name__)

# ── Default column name aliases ───────────────────────────────────────────────
_DEFAULT_COLUMN_MAP = {
    "id":              ["test id", "id", "tc id", "case id", "test case id"],
    "title":           ["title", "name", "test name", "test case name", "summary"],
    "module":          ["module", "feature", "area", "component"],
    "priority":        ["priority", "severity"],
    "preconditions":   ["preconditions", "pre-conditions", "prerequisites", "pre conditions"],
    "steps":           ["steps", "test steps", "actions", "procedure"],
    "expected_result": ["expected result", "expected", "expected outcome", "result"],
    "category":        ["category", "type", "classification"],
    "tags":            ["tags", "labels", "keywords"],
}


def _normalise(text: str) -> str:
    return re.sub(r"\s+", " ", str(text)).strip().lower()


def _safe_filename(name: str) -> str:
    """Make a module name safe to use as a Windows filename component."""
    safe = re.sub(r'[<>:"/\\|?*\s]+', '_', str(name))
    safe = re.sub(r'_+', '_', safe)
    return safe.strip('_').lower() or "general"


def _resolve_columns(df_columns: list[str], column_map: dict) -> dict[str, Optional[str]]:
    """Map spec field names to actual DataFrame column names."""
    normalised = {_normalise(c): c for c in df_columns}
    resolved = {}
    for field, aliases in column_map.items():
        for alias in aliases:
            if alias in normalised:
                resolved[field] = normalised[alias]
                break
        else:
            resolved[field] = None
    return resolved


def _parse_steps(raw: str) -> list[str]:
    """Split a multi-line steps cell into a list of step strings."""
    if not raw or str(raw).strip().lower() in ("nan", "none", ""):
        return []
    lines = [l.strip() for l in str(raw).splitlines() if l.strip()]
    cleaned = []
    for line in lines:
        line = re.sub(r"^\d+[\.\)\-]\s*", "", line)
        if line:
            cleaned.append(line)
    return cleaned


def _parse_tags(raw: str) -> list[str]:
    if not raw or str(raw).strip().lower() in ("nan", "none", ""):
        return []
    return [t.strip().lower() for t in re.split(r"[,;|]", str(raw)) if t.strip()]


def _row_to_spec(row, col: dict, index: int) -> dict:
    def get(field, default=""):
        c = col.get(field)
        if c is None:
            return default
        val = row[c]
        return "" if str(val).strip().lower() in ("nan", "none") else str(val).strip()

    spec_id = get("id") or f"TC{index + 1:04d}"
    return {
        "id":              spec_id,
        "title":           get("title", f"Test case {spec_id}"),
        "category":        get("category", ""),   # Agent 2 assigns if empty
        "module":          _safe_filename(get("module", "general")),
        "priority":        get("priority", "medium").lower(),
        "preconditions":   get("preconditions"),
        "steps":           _parse_steps(get("steps")),
        "expected_result": get("expected_result"),
        "automation_status": "pending",
        "tags":            _parse_tags(get("tags")),
    }


def ingest_excel(
    excel_path: str | Path,
    output_dir: str | Path,
    sheet_name: int | str | None = None,
    column_map: Optional[dict] = None,
) -> dict:
    """
    Parse an Excel test case file (single or multi-sheet) and write YAML spec files.

    sheet_name=None  — read ALL sheets (default)
    sheet_name=0     — first sheet only
    sheet_name="Foo" — named sheet only

    Returns:
        {
            "total": int,            # rows processed across all sheets
            "modules": dict,         # module -> list of spec IDs written
            "output_files": list,    # paths of YAML files written
            "errors": list,          # rows that failed to parse
        }
    """
    try:
        import pandas as pd
    except ImportError:
        raise ImportError("pandas is required for Excel ingestion. pip install pandas openpyxl")

    excel_path = Path(excel_path)
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    col_map = {**_DEFAULT_COLUMN_MAP, **(column_map or {})}

    raw = pd.read_excel(excel_path, sheet_name=sheet_name, dtype=str)

    # Normalise: always work with a dict {sheet_label: DataFrame}
    if isinstance(raw, dict):
        sheets: dict = raw
    else:
        sheets = {"Sheet1": raw}

    logger.info("[INGEST] Loaded '%s': %d sheet(s) — %s",
                excel_path.name, len(sheets), list(sheets.keys()))

    by_module: dict[str, list[dict]] = {}
    errors: list = []

    for sheet_label, df in sheets.items():
        df = df.dropna(how="all")          # skip blank rows
        df.columns = [str(c) for c in df.columns]
        col = _resolve_columns(list(df.columns), col_map)

        logger.info(
            "[INGEST] Sheet '%s': %d rows, %d columns. Column mapping: %s",
            sheet_label, len(df), len(df.columns),
            {k: v for k, v in col.items() if v},
        )

        sheet_fallback = _safe_filename(str(sheet_label))

        for i, row in df.iterrows():
            try:
                spec = _row_to_spec(row, col, int(str(i)))
                # Use sheet name as module fallback when module col is absent/empty
                if not spec["module"] or spec["module"] == "general":
                    spec["module"] = sheet_fallback
                module = spec["module"]
                by_module.setdefault(module, []).append(spec)
            except Exception as exc:
                errors.append({"sheet": sheet_label, "row": i, "error": str(exc)})
                logger.warning("[INGEST] Sheet '%s' row %d failed: %s", sheet_label, i, exc)

    output_files = []
    module_ids: dict[str, list] = {}
    for module, specs in by_module.items():
        safe_module = _safe_filename(module)
        out_file = output_dir / f"{safe_module}_specs.yaml"
        with out_file.open("w", encoding="utf-8") as fh:
            for spec in specs:
                yaml.dump(spec, fh, default_flow_style=False, allow_unicode=True)
                fh.write("---\n")
        output_files.append(out_file)
        module_ids[module] = [s["id"] for s in specs]
        logger.info("[INGEST] Written %d specs -> %s", len(specs), out_file.name)

    total = sum(len(v) for v in by_module.values())
    logger.info("[INGEST] Done: %d specs across %d modules, %d errors.", total, len(by_module), len(errors))

    return {
        "total": total,
        "modules": module_ids,
        "output_files": output_files,
        "errors": errors,
    }
