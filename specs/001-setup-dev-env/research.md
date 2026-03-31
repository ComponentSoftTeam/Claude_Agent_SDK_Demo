# Research: Developer & Test Environment Setup

**Feature**: `001-setup-dev-env` | **Date**: 2026-03-06

All unknowns from the Technical Context are resolved below. No external services
were queried; decisions are based on established Python tooling best practices and
project constraints in `app-features.md` and the clarified spec.

---

## Decision 1: uv Dependency Management Workflow

**Decision**: Use `uv sync` for install and `uv run <cmd>` for all project commands.
Dependencies split into `[project.dependencies]` (runtime) and
`[project.optional-dependencies] dev = [...]` (dev tools).

**Rationale**: `uv sync` installs the exact locked dependency graph from `uv.lock`,
guaranteeing reproducibility. `uv run` activates the managed virtual environment
per invocation without requiring `source .venv/bin/activate`, which simplifies
setup and avoids shell state issues.

**Alternatives considered**:
- `pip + venv` — no lock file support, non-deterministic installs. Rejected.
- `poetry` — constitution mandates `uv`. Rejected.
- `pipenv` — constitution mandates `uv`. Rejected.

---

## Decision 2: Python Version Enforcement

**Decision**: Set `requires-python = ">=3.12,<3.13"` in `pyproject.toml`. When a
developer runs `uv sync` with an incompatible Python, uv rejects the install with
a clear error message before any packages are touched.

**Rationale**: Declarative version pinning in the package manifest is the standard
uv pattern. The `<3.13` upper bound prevents inadvertent breakage from unvetted
Python version bumps.

**Alternatives considered**:
- Runtime `sys.version_info` check in `__init__.py` — redundant given uv's build-time
  enforcement, adds maintenance burden. Rejected.
- `.python-version` file — uv respects this but does not enforce it as a hard gate
  on its own without `requires-python`. Both can coexist; `.python-version` aids IDEs.

---

## Decision 3: Pre-commit Hook Framework and Scope

**Decision**: Use the `pre-commit` package (adrienverge/pre-commit) configured via
`.pre-commit-config.yaml`. Hooks run on commit: `ruff-check` (lint) and `black`
(format check, non-destructive). Unit tests are **not** included in the pre-commit
hook to keep commit latency low.

**Rationale**: `pre-commit` is the de facto standard for Python projects. It manages
hook environments independently of the project venv, ensuring hooks always run even
if the venv is dirty. Excluding unit tests from the hook keeps commit time under
5 seconds (respecting SC-002 spirit); tests run in the merge gate instead.

**Hook configuration**:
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

**Installation command**: `uv run pre-commit install` (run once after `uv sync`).

**Alternatives considered**:
- Manually calling ruff + black in a git hook script — requires maintenance; no
  automatic version pinning. Rejected in favour of the `pre-commit` framework.
- Husky (JavaScript) — wrong ecosystem. Rejected.

---

## Decision 4: pytest-asyncio Mode

**Decision**: Set `asyncio_mode = "auto"` in `[tool.pytest.ini_options]` within
`pyproject.toml`.

**Rationale**: `auto` mode marks all async test functions as asyncio tests without
requiring `@pytest.mark.asyncio` on each one. Since the entire project is async-first
(Claude Agent SDK uses async), this eliminates per-test boilerplate while remaining
safe (only async functions are affected). `asyncio` remains a registered mark for
explicit use in performance tests.

**Alternatives considered**:
- `strict` mode — requires explicit `@pytest.mark.asyncio` decoration. More verbose
  for an async-first codebase. Rejected.
- `auto` with scope pinned to `session` — reduces event loop overhead; set
  `asyncio_mode = "auto"` and `loop_scope = "session"` in config.

---

## Decision 5: Integration Test Credential Skip Pattern

**Decision**: Implement skip logic in `tests/conftest.py` using pytest fixtures
with `pytest.skip()`. Separate fixtures for `anthropic_api_key` and `ms365_credentials`.

**Rationale**: Centralising skip logic in conftest avoids duplicating the check in
every integration test. Fixtures are composable: a test needing both LLM and MS365
can depend on both fixtures. Skip messages explicitly name the missing variable
(satisfying FR-008).

**Pattern**:
```python
import os
import pytest

@pytest.fixture
def anthropic_api_key():
    key = os.getenv("ANTHROPIC_API_KEY")
    if not key:
        pytest.skip("ANTHROPIC_API_KEY not set — skipping LLM test")
    return key

@pytest.fixture
def ms365_credentials():
    missing = [v for v in [
        "MS365_MCP_TENANT_ID", "MS365_MCP_CLIENT_ID",
        "MS365_MCP_CLIENT_SECRET", "MS365_MCP_TARGET_USER"
    ] if not os.getenv(v)]
    if missing:
        pytest.skip(f"MS365 credentials not set: {', '.join(missing)}")
    return {v: os.getenv(v) for v in [
        "MS365_MCP_TENANT_ID", "MS365_MCP_CLIENT_ID",
        "MS365_MCP_CLIENT_SECRET", "MS365_MCP_TARGET_USER"
    ]}
```

**Alternatives considered**:
- `pytest.importorskip` — works for missing packages, not missing env vars. Rejected.
- `@pytest.mark.skipif(not os.getenv(...))` — evaluated at collection time, before
  `load_dotenv()` runs. Rejected.

---

## Decision 6: Code Style — Line Length

**Decision**: 88 characters (Black's default). Configured identically in both
`[tool.black]` and `[tool.ruff]` sections of `pyproject.toml`.

**Rationale**: Black's default is 88; aligning ruff to the same value prevents
conflicts where ruff passes but black reformats. Constitution mandates black; using
its default is the path of least resistance.

---

## Decision 7: Environment Variable Loading

**Decision**: Add `python-dotenv` as a runtime dependency. Each entry point
script (and `conftest.py`) calls `load_dotenv()` at the top. uv installs it
via `uv sync`.

**Rationale**: `python-dotenv` is the standard library for `.env` loading.
Loading in `conftest.py` ensures all integration tests have access to credentials
from `.env` without each test file repeating the call.

**Canonical env vars**: `MS365_MCP_*` variables are used for **both** the MCP
server path and the m365 CLI fallback path. The legacy naming convention is
retired. `app-features.md` and `fetch_and_summarize_correspondence_cli.py`
have been updated accordingly.

---

## Resolved Unknowns Summary

| Unknown | Decision |
|---------|----------|
| Pre-commit framework | `pre-commit` package, ruff + black hooks |
| Scope of pre-commit hooks | lint + format only; unit tests excluded |
| pytest-asyncio mode | `auto` with `loop_scope = "session"` |
| Line length | 88 (Black default), consistent across ruff and black |
| Credential skip pattern | conftest.py fixtures with `pytest.skip()` |
| python-dotenv integration | runtime dep; loaded in conftest.py + entry points |
| Env var naming | `MS365_MCP_*` unified across MCP server and m365 CLI fallback |
