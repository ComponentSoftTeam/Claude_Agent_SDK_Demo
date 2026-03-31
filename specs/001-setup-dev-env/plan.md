# Implementation Plan: Developer & Test Environment Setup

**Branch**: `001-setup-dev-env` | **Date**: 2026-03-06 | **Spec**: [spec.md](spec.md)
**Input**: Feature specification from `/specs/001-setup-dev-env/spec.md`

## Summary

Scaffold the full Python 3.12 project structure using `uv`, configure `ruff` + `black`
quality gates enforced via mandatory `pre-commit` Git hooks, and set up a two-layer
pytest suite (`tests/unit/`, `tests/integration/`) with separate `@pytest.mark.llm`
and `@pytest.mark.ms365` marks for selective credential-gated test execution.
All configuration lives in `pyproject.toml`; a `.env.example` documents the five
required credentials. Target platforms: Linux, macOS, WSL2.

## Technical Context

**Language/Version**: Python 3.12
**Primary Dependencies**: uv (package manager), pytest, pytest-asyncio, ruff, black,
pydantic v2, claude-agent-sdk, python-dotenv, pre-commit
**Storage**: N/A
**Testing**: pytest + pytest-asyncio (`asyncio_mode = "auto"`)
**Target Platform**: Linux, macOS, WSL2 on Windows (Windows native excluded)
**Project Type**: dev-environment setup / project scaffolding
**Performance Goals**: Setup completes in ≤15 min (SC-001); unit test suite runs in ≤30 s (SC-002)
**Constraints**: Unit tests must pass with zero network access and zero credentials set
**Scale/Scope**: Single developer machine; one-time setup per clone

## Constitution Check

*Gate passed — no violations. Re-checked after Phase 1 design: still clean.*

| Principle | Status | Notes |
|-----------|--------|-------|
| I — Code Quality | **Satisfies** | This feature *creates* the ruff + black + pre-commit infrastructure that enforces Principle I for all future features. |
| II — Testing | **Satisfies** | Sets up `tests/unit/` and `tests/integration/` with correct marks. TDD applies via acceptance scenarios in the spec. |
| III — UX Consistency | **N/A** | No agent output in this feature. |
| IV — Performance | **Satisfies** | SC-001 (≤15 min) and SC-002 (≤30 s) documented. No agent calls → model right-sizing rules don't apply. |
| V — Simplicity & Safety | **Satisfies** | No agents, no subagents, no hooks. Pure file creation and configuration. Minimal scope. |

## Project Structure

### Documentation (this feature)

```text
specs/001-setup-dev-env/
├── plan.md              # This file (/speckit.plan output)
├── research.md          # Phase 0 output (/speckit.plan)
├── data-model.md        # Phase 1 output (/speckit.plan)
├── quickstart.md        # Phase 1 output — developer setup guide
└── tasks.md             # Phase 2 output (/speckit.tasks — NOT created here)
```

### Source Code (repository root)

```text
pyproject.toml                    # uv-managed: deps, ruff, black, pytest config
.env.example                      # Template for 5 required credentials
.pre-commit-config.yaml           # Pre-commit hooks: ruff-check + black
.gitignore                        # (updated) excludes .env, .venv, __pycache__, etc.
src/
├── __init__.py
├── agents/                       # AgentDefinition factories (future features)
├── prompts/                      # Prompt templates (future features)
└── models/                       # Pydantic models (future features)
tests/
├── conftest.py                   # Shared fixtures; credential-skip logic
├── unit/
│   └── __init__.py
└── integration/
    └── __init__.py
```

**Structure Decision**: Option 1 (single project) per `app-features.md`. `src/`
subdirectories are scaffolded as empty placeholders for future feature implementations.
`tests/conftest.py` handles the credential-skip fixtures centrally so individual
integration tests don't duplicate the skip logic.

## Complexity Tracking

*No violations detected — table not required.*
