"""
Agent 3 — AI-assisted test script generation.
Routes through touchpoint="generation" — defaults to Gemini free tier
for cost-effective bulk backlog conversion.

Workflow:
  1. Parse a YAML spec (from test_specs/ or Agent 2 output)
  2. Call AI with the project's page objects and fixture context
  3. Validate generated Python via AST parsing
  4. Write to tests/generated/ for human review before merging

Generated scripts NEVER auto-merge (FR-2 human gate).
Track acceptance rate (% of draft surviving review unchanged) as the
key quality metric for this pipeline (NFR-7: target ≥80%).
"""
import ast
import textwrap
from pathlib import Path
from typing import Union

import yaml
import ai_services.ai_client as ai_client

_SYSTEM = """You are a senior QA automation engineer writing pytest + Playwright tests
for the Onlygood ESG platform.

Project conventions:
- Browser automation: Playwright (sync API)
- Test runner: pytest with Allure decorators
- Pattern: Page Object Model — pages are in pages/
- Available fixtures (injected automatically by pytest — never import them):
    page, browser_context, login_page, fill_form, fill_form_1,
    logout_page, formula_check_page
- Existing page classes:
    LoginPage  (pages/login_page.py)
    FillForm   (pages/fill_form.py)
    FillForm1  (pages/fill_form_1.py)
    LogoutPage (pages/logout.py)
    FormulaCheckPage (pages/formula_check.py)

Rules:
- Return ONLY valid Python — no markdown fences, no explanation text.
- Start with: import allure / import pytest  (on separate lines)
- Decorate with @allure.title(...) and @allure.severity(...)
- Function name must start with test_
- Write descriptive assertion failure messages
- Never hard-code credentials — use fixtures that already handle login
"""


def spec_to_pytest(spec: Union[dict, str, Path]) -> str:
    """
    Convert a test spec (dict, YAML string, or .yaml Path) into a pytest function.
    Validates Python AST before returning. Raises ValueError on invalid code.
    """
    if isinstance(spec, Path):
        spec = yaml.safe_load(spec.read_text(encoding="utf-8"))
    elif isinstance(spec, str):
        spec = yaml.safe_load(spec)

    spec_yaml = yaml.dump(spec, default_flow_style=False, allow_unicode=True)
    prompt = (
        f"Generate a complete pytest test function for this test spec:\n\n"
        f"{spec_yaml}\n\n"
        f"Test ID: {spec.get('id', 'TCXXX')} | "
        f"Category: {spec.get('category', 'important')} | "
        f"Priority: {spec.get('priority', 'medium')}"
    )

    # touchpoint="generation" routes to Gemini (free tier) by default
    code = ai_client.complete(prompt, system=_SYSTEM, touchpoint="generation", max_tokens=1200).strip()

    # Strip markdown fences the model might add despite instructions
    if code.startswith("```"):
        lines = code.splitlines()
        start = 1
        end = len(lines) - 1 if lines[-1].strip() == "```" else len(lines)
        code = "\n".join(lines[start:end])

    try:
        ast.parse(code)
    except SyntaxError as exc:
        raise ValueError(f"AI-generated code has a syntax error: {exc}\n\nCode:\n{code}") from exc

    return code


def batch_generate(
    specs_dir: Union[str, Path],
    output_dir: Union[str, Path],
) -> list[tuple]:
    """
    Generate pytest functions for all *.yaml specs in specs_dir.
    Writes each to output_dir/test_<id>.py for human review.

    Skips specs with category="manual-only" or category="retired".

    Returns list of (spec_id, output_path, success: bool, error: str | None).
    """
    specs_dir = Path(specs_dir)
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    _SKIP_CATEGORIES = {"manual-only", "retired", "manual_only"}

    # Files that are not test spec collections — skip them
    _NON_SPEC_PREFIXES = ("rationalized_", "rationalization_")

    results = []
    for spec_file in sorted(specs_dir.glob("*.yaml")):
        if any(spec_file.name.startswith(p) for p in _NON_SPEC_PREFIXES):
            print(f"  [SKIP] {spec_file.name} -- not a test spec file")
            continue
        for spec in yaml.safe_load_all(spec_file.read_text(encoding="utf-8")):
            if not spec or not isinstance(spec, dict):
                continue
            if spec.get("category") in _SKIP_CATEGORIES:
                print(f"  [SKIP] {spec.get('id', spec_file.stem)} -- category={spec.get('category')}")
                continue

            spec_id = spec.get("id", spec_file.stem)
            out_path = output_dir / f"test_{spec_id.lower()}.py"

            try:
                header = textwrap.dedent(f"""\
                    # AUTO-GENERATED — review before merging into tests/
                    # Source  : {spec_file.name}
                    # Spec ID : {spec_id}
                    # Category: {spec.get('category', 'unknown')}
                    # Title   : {spec.get('title', '')}
                """)
                body = spec_to_pytest(spec)
                out_path.write_text(header + "\n" + body + "\n", encoding="utf-8")
                results.append((spec_id, out_path, True, None))
                print(f"  [OK]  {spec_id} -> {out_path.name}")
            except Exception as exc:
                results.append((spec_id, out_path, False, str(exc)))
                print(f"  [ERR] {spec_id}: {exc}")

    return results
