"""
End-to-end 3-agent pipeline — matches the architecture diagram:

  Excel test case backlog
          ↓
  Agent 1 — ingestion     (ingestion.py)
    Parses Excel rows into structured YAML specs
          ↓
  Agent 2 — rationalization   (rationalizer.py + deduplicator.py)
    Classifies categories, deduplicates, separates automatable from manual
          ↓
  Agent 3 — script generation   (test_generator.py)
    Generates pytest + Playwright code for automatable specs
          ↓
  Reviewed automation scripts (tests/generated/)

Usage:
    from ai_services.pipeline import run_pipeline
    summary = run_pipeline("path/to/TestCases.xlsx")
    print(summary)

Or run from the CLI:
    python -m ai_services.pipeline TestCases.xlsx
"""
import logging
from pathlib import Path
from typing import Optional

import ai_services.ai_client as ai_client

logger = logging.getLogger(__name__)


def run_pipeline(
    excel_path: str | Path,
    specs_dir: str | Path = "test_specs",
    generated_dir: str | Path = "tests/generated",
    use_ai_classification: bool = True,
    dedup_threshold: float = 0.92,
    max_generate: Optional[int] = None,
) -> dict:
    """
    Run the full 3-agent pipeline end-to-end.

    Args:
        excel_path:            Path to the Excel test case backlog.
        specs_dir:             Where Agent 1 writes YAML specs (and Agent 2 reads from).
        generated_dir:         Where Agent 3 writes draft pytest scripts.
        use_ai_classification: Whether Agent 2 calls AI for ambiguous categories.
        dedup_threshold:       Cosine similarity threshold for duplicate detection.
        max_generate:          Cap the number of scripts Agent 3 generates (useful for trials).

    Returns:
        Summary dict with counts from each agent.
    """
    excel_path = Path(excel_path)
    specs_dir = Path(specs_dir)
    generated_dir = Path(generated_dir)

    print("\n" + "=" * 60)
    print("ONLYGOOD TEST AUTOMATION PIPELINE")
    print("=" * 60)

    # ── Agent 1: Ingestion ────────────────────────────────────────────────────
    print("\n[Agent 1] Ingestion -- parsing Excel -> YAML specs")
    from ai_services.ingestion import ingest_excel
    ingest_result = ingest_excel(excel_path, output_dir=specs_dir)

    print(f"  Ingested : {ingest_result['total']} specs across "
          f"{len(ingest_result['modules'])} modules")
    if ingest_result["errors"]:
        print(f"  Errors   : {len(ingest_result['errors'])} rows failed to parse")

    # ── Agent 2: Rationalization ──────────────────────────────────────────────
    print("\n[Agent 2] Rationalization -- classify, dedup, filter")
    from ai_services.rationalizer import rationalize_specs_dir
    rat_result = rationalize_specs_dir(
        specs_dir=specs_dir,
        output_dir=specs_dir,
        use_ai_for_ambiguous=use_ai_classification,
    )

    automatable = rat_result["automatable"]
    print(f"  Automatable  : {len(automatable)}")
    print(f"  Manual-only  : {len(rat_result['manual_only'])}")
    print(f"  Retired      : {len(rat_result['retired'])}")
    print(f"  Dedup removed: {len(rat_result['removed_ids'])}")

    if rat_result["duplicates"]:
        print("\n  Near-duplicate pairs (review and consolidate):")
        for id_a, id_b, score in rat_result["duplicates"][:10]:
            print(f"    {id_a} <-> {id_b}  (similarity={score:.3f})")
        if len(rat_result["duplicates"]) > 10:
            print(f"    … and {len(rat_result['duplicates']) - 10} more (see rationalized_report.yaml)")

    # ── Agent 3: Script generation ────────────────────────────────────────────
    print(f"\n[Agent 3] Script generation -- {len(automatable)} specs -> pytest code")
    print(f"  Provider: {ai_client._TOUCHPOINT_MAP.get('generation', 'gemini')} "
          f"(touchpoint=generation)")

    to_generate = automatable[:max_generate] if max_generate else automatable
    if max_generate and len(automatable) > max_generate:
        print(f"  [LIMIT] Generating first {max_generate} of {len(automatable)} "
              f"(max_generate cap applied)")

    from ai_services.test_generator import spec_to_pytest
    import textwrap

    generated_dir.mkdir(parents=True, exist_ok=True)
    gen_ok, gen_fail = [], []

    for spec in to_generate:
        spec_id = spec.get("id", "UNKNOWN")
        out_path = generated_dir / f"test_{spec_id.lower()}.py"
        try:
            header = textwrap.dedent(f"""\
                # AUTO-GENERATED — review before merging into tests/
                # Spec ID : {spec_id}
                # Category: {spec.get('category', 'unknown')}
                # Title   : {spec.get('title', '')}
                import allure
                import pytest
            """)
            code = spec_to_pytest(spec)
            out_path.write_text(header + "\n" + code + "\n", encoding="utf-8")
            gen_ok.append(spec_id)
            print(f"  [OK]  {spec_id} -> {out_path.name}")
        except Exception as exc:
            gen_fail.append({"id": spec_id, "error": str(exc)})
            print(f"  [ERR] {spec_id}: {exc}")

    # ── Usage summary ─────────────────────────────────────────────────────────
    ai_client.print_usage_summary()

    print("\n" + "=" * 60)
    print("PIPELINE COMPLETE")
    print(f"  Total input specs   : {ingest_result['total']}")
    print(f"  After dedup         : {len(automatable) + len(rat_result['manual_only']) + len(rat_result['retired'])}")
    print(f"  Scripts generated   : {len(gen_ok)}")
    print(f"  Generation failures : {len(gen_fail)}")
    print(f"  Output directory    : {generated_dir}")
    print("=" * 60)
    print("Next step: review scripts in tests/generated/ and move approved ones to tests/\n")

    return {
        "ingestion": ingest_result,
        "rationalization": {
            "automatable": len(automatable),
            "manual_only": len(rat_result["manual_only"]),
            "retired": len(rat_result["retired"]),
            "duplicates_found": len(rat_result["duplicates"]),
            "removed_duplicates": len(rat_result["removed_ids"]),
        },
        "generation": {
            "attempted": len(to_generate),
            "succeeded": len(gen_ok),
            "failed": len(gen_fail),
            "output_dir": str(generated_dir),
        },
        "ai_usage": ai_client.get_usage_log(),
    }


# ── CLI entry point ───────────────────────────────────────────────────────────
if __name__ == "__main__":
    import sys
    import argparse
    from dotenv import load_dotenv
    load_dotenv()

    parser = argparse.ArgumentParser(description="Onlygood test automation pipeline")
    parser.add_argument("excel", help="Path to Excel test case file")
    parser.add_argument("--specs-dir", default="test_specs", help="YAML spec output dir")
    parser.add_argument("--generated-dir", default="tests/generated", help="Generated script output dir")
    parser.add_argument("--no-ai-classify", action="store_true", help="Skip AI classification (rules only)")
    parser.add_argument("--max-generate", type=int, default=None, help="Cap number of scripts to generate")
    parser.add_argument("--dedup-threshold", type=float, default=0.92, help="Dedup cosine threshold")
    args = parser.parse_args()

    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")

    run_pipeline(
        excel_path=args.excel,
        specs_dir=args.specs_dir,
        generated_dir=args.generated_dir,
        use_ai_classification=not args.no_ai_classify,
        dedup_threshold=args.dedup_threshold,
        max_generate=args.max_generate,
    )
