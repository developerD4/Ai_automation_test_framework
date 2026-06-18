# Onlygood AI-Augmented Test Automation Framework

End-to-end UI testing for the Onlygood ESG platform — Python · Pytest · Playwright · AI layer (Groq + Hermes/Ollama).

---

## Quick start (fresh machine)

```bash
# 1. Clone
git clone <repository-url>
cd Automation_Update

# 2. Create and activate virtual environment
python -m venv venv
venv\Scripts\activate          # Windows
# source venv/bin/activate     # Mac / Linux

# 3. Install dependencies
pip install -r requirements.txt

# 4. Install Playwright browser
playwright install chromium

# 5. Copy and fill in credentials
# Edit .env — set BASE_URL, LOGIN_USERNAME, LOGIN_PASSWORD, GROQ_API_KEY
```

---

## Project structure

```
Automation_Update/
│
├── pages/                   # Page Object Model classes
│   ├── base_page.py         # Base class with self-healing locator support
│   ├── login_page.py
│   ├── fill_form.py
│   ├── fill_form_1.py
│   ├── formula_check.py
│   └── logout.py
│
├── tests/                   # Test scripts
│   ├── test_login.py
│   └── generated/           # AI-generated drafts (review before merging)
│
├── test_specs/              # Versioned YAML test case specs
│   ├── authentication_specs.yaml
│   ├── emission_data_specs.yaml
│   └── rationalization_matrix.yaml
│
├── ai_services/             # AI integration layer
│   ├── ai_client.py         # Provider router (Groq / Ollama / Gemini / Anthropic)
│   ├── locator_healer.py    # Self-healing Playwright locators
│   ├── rca_analyzer.py      # Failure root-cause analysis (Hermes via Ollama)
│   ├── test_generator.py    # Generate pytest scripts from YAML specs (Groq)
│   ├── data_generator.py    # Test data — Faker + AI edge cases
│   ├── deduplicator.py      # Local embedding dedup (sentence-transformers)
│   ├── ingestion.py         # Agent 1 — Excel → YAML specs
│   ├── rationalizer.py      # Agent 2 — classify, dedup, filter
│   ├── pipeline.py          # Orchestrates all 3 agents end-to-end
│   └── providers/
│       ├── anthropic_provider.py
│       ├── gemini_provider.py
│       ├── groq_provider.py
│       └── ollama_provider.py   # Hermes (nous-hermes3)
│
├── config/
│   └── config.py
├── screenshots/             # Auto-saved on every test
├── allure-results/          # Allure raw results
├── conftest.py              # Fixtures, hooks, RCA integration
├── pytest.ini
├── requirements.txt
└── .env                     # Credentials and API keys (never commit)
```

---

## Environment variables (`.env`)

```env
# Application
BASE_URL=https://dev.onlygood.world
LOGIN_USERNAME=your@email.com
LOGIN_PASSWORD=yourpassword
LOGIN_USERNAME_INVALID=bad@email.com
LOGIN_PASSWORD_INVALID=badpassword

# AI providers
GROQ_API_KEY=gsk_...           # Required — get free key at console.groq.com
ANTHROPIC_API_KEY=             # Optional — only needed if AI_PROVIDER_RCA=anthropic
GOOGLE_AI_API_KEY=             # Optional — only needed if AI_PROVIDER_GENERATION=gemini

# Provider routing (defaults shown — uncomment to override)
# AI_PROVIDER_GENERATION=groq
# AI_PROVIDER_HEALING=groq
# AI_PROVIDER_RCA=ollama       # Hermes via Ollama (local)
# AI_PROVIDER_DATA=groq

# Ollama / Hermes (for RCA)
# OLLAMA_HOST=http://localhost:11434
# OLLAMA_MODEL_RCA=nous-hermes3
```

---

## Running tests

### Run all tests
```bash
pytest tests/
```

### Run a specific file
```bash
pytest tests/test_login.py
```

### Run a specific test
```bash
pytest tests/test_login.py::TestLogin::test_login_success
```

### Run by marker (subset)
```bash
pytest -m smoke                  # login + critical paths only
pytest -m regression             # full suite
pytest -m authentication         # auth tests only
pytest -m data_entry             # emission data tests only
pytest -m "smoke and not manual" # smoke excluding manual
```

### Run in parallel (pytest-xdist)
```bash
pytest tests/ -n auto            # uses all CPU cores
pytest tests/ -n 4               # 4 parallel workers
```

### Retry flaky tests (pytest-rerunfailures)
```bash
pytest tests/ --reruns 1 --reruns-delay 2
```

---

## Reports

### HTML report
Auto-generated after every run:
```
report.html    — open in any browser
report.json    — machine-readable JSON
screenshots/   — one PNG per test
```

### Allure report (richer, with screenshots + AI RCA)
```bash
# Run with Allure output
pytest tests/ --alluredir=allure-results

# Open the interactive report
allure serve allure-results
```

---

## AI pipeline (Excel → automated tests)

Converts the manual Excel test case backlog into reviewed pytest scripts in three steps.

### Run the full pipeline
```bash
python -m ai_services.pipeline path\to\TestCases.xlsx
```

Options:
```bash
python -m ai_services.pipeline TestCases.xlsx --max-generate 50   # trial run, first 50 specs
python -m ai_services.pipeline TestCases.xlsx --no-ai-classify    # rules-only classification
python -m ai_services.pipeline TestCases.xlsx --dedup-threshold 0.88
```

### What it does
| Step | Agent | Output |
|------|-------|--------|
| Parse Excel | Agent 1 — ingestion | `test_specs/<module>_specs.yaml` |
| Classify + dedup | Agent 2 — rationalization | `test_specs/rationalized_automatable.yaml` |
| Generate code | Agent 3 — script generation | `tests/generated/test_<id>.py` |

After generation, **review each script in `tests/generated/`**, then move approved files to `tests/`.

### Generate scripts from existing YAML specs
```python
from ai_services.test_generator import batch_generate
results = batch_generate("test_specs/", "tests/generated/")
```

### Run deduplication only
```python
from ai_services.deduplicator import dedup_specs_dir
result = dedup_specs_dir("test_specs/")
print(result["duplicates"])   # pairs above similarity threshold
```

---

## AI features detail

### Hermes RCA (requires Ollama)
When a test fails, Hermes analyzes the stack trace and classifies the failure as:
- `PRODUCT_BUG` — real defect in the application
- `SCRIPT_ISSUE` — problem in the test code
- `ENVIRONMENT_ISSUE` — infra/data problem, not a real failure
- `LOCATOR_DRIFT` — a CSS/XPath selector changed after a UI update

The analysis is attached to the Allure report automatically. **RCA never blocks the test result.**

**One-time Ollama + Hermes setup:**
```bash
# 1. Install Ollama — https://ollama.com/download/windows
# 2. Pull the Hermes model (downloads ~4 GB)
ollama pull nous-hermes3
# 3. Ollama starts automatically on Windows after install
```

### Self-healing locators
Wrap a locator with `HealingLocator` and it automatically tries fallback selectors when the primary breaks:
```python
from ai_services.locator_healer import HealingLocator

self.save_btn = HealingLocator(
    page,
    primary="button.save-entry",
    fallbacks=["button[name='Save Entry']", "button:has-text('Save Entry')"],
    label="Save Entry button",
)
```
A healing report prints at session end listing every auto-healed selector to update.

### AI test data generation
```python
from ai_services.data_generator import emission_quantity, ai_edge_cases

qty = emission_quantity("boundary_high")   # 99999
edges = ai_edge_cases("CO2 emission quantity in tonnes", count=5)
```

---

## Provider routing

All AI calls route through `ai_services/ai_client.py`. Switch any provider with a single env var — no code changes needed.

| Touchpoint | Default provider | Default model |
|------------|-----------------|---------------|
| `generation` | Groq | `llama-3.3-70b-versatile` |
| `healing` | Groq | `llama-3.1-8b-instant` |
| `rca` | Ollama | `nous-hermes3` (Hermes) |
| `data` | Groq | `llama-3.3-70b-versatile` |

To switch RCA back to Groq (if Ollama isn't available):
```env
AI_PROVIDER_RCA=groq
```

---

## Troubleshooting

| Problem | Fix |
|---------|-----|
| `Browser executable not found` | `playwright install chromium` |
| `Module not found` | `pip install -r requirements.txt` |
| `GROQ_API_KEY not set` | Add your key to `.env` — get one free at console.groq.com |
| `Cannot reach Ollama` | Run `ollama serve` or reinstall Ollama |
| `Hermes model not found` | Run `ollama pull nous-hermes3` |
| `Gemini 429 RESOURCE_EXHAUSTED limit=0` | The key is an OAuth token, not an API key. Get an `AIza...` key from aistudio.google.com |
| `Login failed / no heading` | Check `BASE_URL`, `LOGIN_USERNAME`, `LOGIN_PASSWORD` in `.env` |
| Tests passing locally, failing in CI | Containerize with Docker — runner env must match local |

---

## Common command reference

```bash
# Tests
pytest tests/                                        # run all
pytest tests/ -m smoke                               # smoke only
pytest tests/ -m regression --alluredir=allure-results  # regression + Allure
pytest tests/ -n auto                                # parallel
pytest tests/ --reruns 1 --reruns-delay 2            # with retry

# Reports
allure serve allure-results                          # open Allure

# AI pipeline
python -m ai_services.pipeline TestCases.xlsx        # full backlog run
python -m ai_services.pipeline TestCases.xlsx --max-generate 10  # trial

# Utilities
ollama pull nous-hermes3                             # download Hermes
ollama list                                          # list local models
ollama serve                                         # start Ollama manually
```
