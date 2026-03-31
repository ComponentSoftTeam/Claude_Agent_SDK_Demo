# Data Model: Developer & Test Environment Setup

**Feature**: `001-setup-dev-env` | **Date**: 2026-03-06

This feature produces no runtime data model (no database, no API entities). The
"data model" here is the **configuration schema** — the canonical structure of every
file this feature creates or modifies. This serves as the authoritative reference for
task implementation and acceptance testing.

---

## 1. `pyproject.toml` Schema

Top-level sections and their mandatory content:

```toml
[project]
name = "customer-deep-research"
version = "0.1.0"
description = "AI-powered customer research agent using Claude Agent SDK and MS365"
requires-python = ">=3.12,<3.13"
dependencies = [
    "anthropic",                    # Claude API SDK
    "claude-agent-sdk",             # Multi-agent orchestration framework
    "pydantic>=2.0",               # Data validation (Pydantic v2)
    "python-dotenv",               # .env file loading
    # MS365 MCP server runs via npx (no Python package needed)
]

[project.optional-dependencies]
dev = [
    "pytest",
    "pytest-asyncio",
    "pytest-claude-agent-sdk",     # Agent testing utilities
    "ruff",
    "black",
    "pre-commit",
]

[tool.ruff]
line-length = 88
select = ["E", "F", "I", "W"]    # pycodestyle errors, pyflakes, isort, warnings
ignore = []
exclude = [".venv", "__pycache__", "specs/", ".specify/"]

[tool.black]
line-length = 88
target-version = ["py312"]
exclude = '''
/(
    \.venv
  | __pycache__
  | specs
  | \.specify
)/
'''

[tool.pytest.ini_options]
asyncio_mode = "auto"
asyncio_default_fixture_loop_scope = "session"
testpaths = ["tests"]
markers = [
    "llm: marks tests that make real Claude API calls (deselect with '-m not llm')",
    "ms365: marks tests that make real MS365 API calls (deselect with '-m not ms365')",
    "asyncio: marks tests requiring async execution",
    "performance: marks tests with latency assertions (tracked separately)",
]
```

---

## 2. `.env.example` Schema

Canonical template — all five variables, grouped by service:

```dotenv
# ── Claude API ──────────────────────────────────────────────────────────────
# Obtain from: https://console.anthropic.com → API Keys
ANTHROPIC_API_KEY=sk-ant-...

# ── MS365 MCP Server (primary) ──────────────────────────────────────────────
# Obtain from: Azure Portal → App Registrations → <your-app> → Overview / Certificates & secrets
# Required for: all @pytest.mark.ms365 tests and production MCP-based email fetch
MS365_MCP_TENANT_ID=xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx
MS365_MCP_CLIENT_ID=xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx
MS365_MCP_CLIENT_SECRET=<client-secret-value>
MS365_MCP_TARGET_USER=user@yourdomain.com

# ── m365 CLI Fallback ────────────────────────────────────────────────────────
# Required only when using fetch_and_summarize_correspondence_cli.py
# Uses the same MS365_MCP_* variables as the MCP server path (see above).
```

---

## 3. `.pre-commit-config.yaml` Schema

```yaml
repos:
  - repo: https://github.com/astral-sh/ruff-pre-commit
    rev: v0.9.9
    hooks:
      - id: ruff
        args: [--fix]
  - repo: https://github.com/psf/black
    rev: 25.1.0
    hooks:
      - id: black
```

**Behaviour**: `ruff --fix` auto-corrects safe lint issues on commit; `black`
reformats files. If either fails after correction, the commit is blocked and the
developer sees the diff.

---

## 4. `tests/conftest.py` Schema

```python
import os
import pytest
from dotenv import load_dotenv

load_dotenv()  # Load .env before any fixture runs


@pytest.fixture(scope="session")
def anthropic_api_key() -> str:
    """Skip LLM-dependent tests when ANTHROPIC_API_KEY is absent."""
    key = os.getenv("ANTHROPIC_API_KEY")
    if not key:
        pytest.skip("ANTHROPIC_API_KEY not set — skipping @pytest.mark.llm test")
    return key


@pytest.fixture(scope="session")
def ms365_credentials() -> dict:
    """Skip MS365-dependent tests when any MS365 credential is absent."""
    required = [
        "MS365_MCP_TENANT_ID",
        "MS365_MCP_CLIENT_ID",
        "MS365_MCP_CLIENT_SECRET",
        "MS365_MCP_TARGET_USER",
    ]
    missing = [v for v in required if not os.getenv(v)]
    if missing:
        pytest.skip(
            f"MS365 credentials not set ({', '.join(missing)}) "
            f"— skipping @pytest.mark.ms365 test"
        )
    return {v: os.getenv(v) for v in required}
```

---

## 5. Directory Scaffold

```text
src/
├── __init__.py               # Empty; marks src as package
├── agents/
│   └── __init__.py           # Empty placeholder
├── prompts/
│   └── __init__.py           # Empty placeholder
└── models/
    └── __init__.py           # Empty placeholder

tests/
├── conftest.py               # See schema above
├── unit/
│   └── __init__.py           # Empty; marks unit as package
└── integration/
    └── __init__.py           # Empty; marks integration as package
```

---

## 6. `.gitignore` Required Entries

```gitignore
# Credentials (never commit)
.env

# Python virtual environment
.venv/
venv/

# Python bytecode
__pycache__/
*.pyc
*.pyo

# Build artifacts
dist/
build/
*.egg-info/

# uv lock (tracked) vs cache (not tracked)
.uv/

# Temporary output files
tmp/
*.tmp

# Test coverage
.coverage
htmlcov/
```

---

## 7. Pytest Mark Taxonomy

| Mark | Used For | Credential Required | Skip Fixture |
|------|----------|---------------------|--------------|
| `llm` | Tests making real Claude API calls | `ANTHROPIC_API_KEY` | `anthropic_api_key` |
| `ms365` | Tests making real MS365 API calls | All 4 `MS365_MCP_*` vars | `ms365_credentials` |
| `asyncio` | Async tests requiring explicit marking | None | None |
| `performance` | Tests with latency assertions | Varies | Varies |
