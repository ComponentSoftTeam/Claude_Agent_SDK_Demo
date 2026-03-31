# Tasks: Developer & Test Environment Setup

**Input**: Design documents from `/specs/001-setup-dev-env/`
**Prerequisites**: plan.md ✅ | spec.md ✅ | research.md ✅ | data-model.md ✅ | quickstart.md ✅

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no shared dependencies)
- **[Story]**: Which user story this task belongs to (US1–US4)
- Exact file paths in every task description

## Path Conventions

Single project layout (`src/`, `tests/` at repository root) per `plan.md`.

---

## Phase 1: Setup (Project Initialization)

**Purpose**: Create the file system structure that everything else builds on.

- [X] T001 Create directory scaffold per `plan.md` — create empty `src/__init__.py`, `src/agents/__init__.py`, `src/prompts/__init__.py`, `src/models/__init__.py`
- [X] T002 [P] Create `pyproject.toml` with `[project]` metadata section: `name`, `version = "0.1.0"`, `description`, `requires-python = ">=3.12,<3.13"` per `data-model.md §1`
- [X] T003 [P] Update `.gitignore` with all required exclusions per `data-model.md §6` (`.env`, `.venv/`, `__pycache__/`, `dist/`, `build/`, `*.egg-info/`, `.uv/`, `tmp/`, `.coverage`, `htmlcov/`)

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Core project configuration — MUST complete before any user story work.

**⚠️ CRITICAL**: No user story can be implemented or tested until this phase is complete.

- [X] T004 Complete `pyproject.toml` — add `[project.dependencies]`, `[project.optional-dependencies.dev]`, `[tool.ruff]`, `[tool.black]`, and `[tool.pytest.ini_options]` (including `markers`, `asyncio_mode = "auto"`, `asyncio_default_fixture_loop_scope = "session"`, `testpaths`) per `data-model.md §1`
- [X] T005 [P] Create `tests/conftest.py` with `load_dotenv()` at module level, `anthropic_api_key` session-scoped fixture with `pytest.skip()` when absent, and `ms365_credentials` session-scoped fixture that checks all 4 `MS365_MCP_*` vars and lists missing ones in skip message per `data-model.md §4`
- [X] T006 Run `uv sync --extra dev` from project root and verify exit code 0; run `uv run python --version` and confirm output is `Python 3.12.x`

**Checkpoint**: Foundation ready — user story implementation can now begin.

---

## Phase 3: User Story 1 — New Developer Onboarding (Priority: P1) 🎯 MVP

**Goal**: A developer (or coding agent) on a fresh clone can complete the full setup sequence and run the project importably within 15 minutes.

**Independent Test**: Run `uv sync --extra dev` on a clean clone, then `uv run python -c "import anthropic; import pydantic; print('OK')"` — must print `OK` with no import errors.

> **TDD**: Write T007 first and confirm it fails before T006 is complete, then make it pass.

- [X] T007 [P] [US1] Write `tests/unit/test_001_setup_dev_env.py` — TDD: `test_python_version_is_312` (assert `sys.version_info >= (3, 12)`), `test_critical_packages_importable` (import `anthropic`, `pydantic`, `dotenv`), `test_claude_agent_sdk_importable` (import `claude_agent_sdk`) — write first and confirm fails on bare Python before deps installed (acceptance scenario 3)
- [X] T008 [P] [US1] Create `.env.example` with all 5 documented credential variables, grouped sections (Claude API / MS365 MCP Server / m365 CLI Fallback), and per-variable instructions for obtaining each value per `data-model.md §2`
- [X] T009 [US1] Verify acceptance scenarios 1 & 2 — (1) run `uv run pytest tests/unit/ -v` and confirm `test_001_setup_dev_env.py` passes; (2) run `uv run python -c "import os; os.environ.pop('ANTHROPIC_API_KEY', None); from dotenv import load_dotenv; load_dotenv()"` without `.env` present and confirm no crash; update `quickstart.md` Troubleshooting table if any gap found

**Checkpoint**: User Story 1 fully functional — developer can onboard and run the project.

---

## Phase 4: User Story 2 — Unit Test Execution (Priority: P2)

**Goal**: A developer runs `uv run pytest tests/unit/` with no credentials set and gets pass/fail feedback in under 30 seconds.

**Independent Test**: Unset all env vars, run `uv run pytest tests/unit/ -v` — must exit 0 in <30 s with all tests passing.

- [X] T010 [US2] Extend `tests/unit/test_001_setup_dev_env.py` — add `test_no_credentials_required` that asserts `os.getenv("ANTHROPIC_API_KEY")` is not required for the test to pass (explicitly removes it from env for the assertion); run `uv run pytest tests/unit/ -v` without any credentials set and confirm exit code 0, runtime <30 s (acceptance scenarios 1-2)
- [X] T011 [US2] Verify failure output format per acceptance scenario 3 — add a temporary `assert False, "deliberate_failure_marker"` to `tests/unit/test_001_setup_dev_env.py`, run `uv run pytest tests/unit/ -v`, confirm output shows: file path `tests/unit/test_001_setup_dev_env.py`, function name, and `deliberate_failure_marker` assertion text; then remove the deliberate failure

**Checkpoint**: Unit test suite independently runnable with zero credentials — inner dev loop ready.

---

## Phase 5: User Story 3 — Code Quality Gate (Priority: P2)

**Goal**: A developer runs `uv run ruff check .` and `uv run black --check .` and gets deterministic pass/fail. Pre-commit hooks block non-conforming commits.

**Independent Test**: Run `uv run ruff check . && uv run black --check .` — both must exit 0 after any auto-fix pass.

> **TDD**: Write T013 first and confirm it fails before pre-commit config exists, then make it pass.

- [X] T012 [P] [US3] Create `.pre-commit-config.yaml` with `ruff-pre-commit` (ruff with `--fix`) and `black` hooks, pinned to specific versions per `data-model.md §3`
- [X] T013 [P] [US3] Write `tests/unit/test_001_quality_gate.py` — TDD: `test_ruff_available` (assert `uv run ruff --version` exits 0), `test_black_available` (assert `uv run black --version` exits 0), `test_ruff_passes_on_clean_code` (write clean Python to `tmp_path`, run ruff, assert exit 0), `test_black_passes_on_formatted_code` (write black-formatted Python to `tmp_path`, run black --check, assert exit 0) — write first and confirm failures before deps installed (acceptance scenarios 1-2)
- [X] T014 [US3] Run `uv run pre-commit install` and verify `.git/hooks/pre-commit` file exists and is executable (acceptance scenario setup for US3)
- [X] T015 [US3] Run `uv run black .` to auto-format all project files, then verify `uv run black --check .` exits 0; run `uv run ruff check . --fix` and verify `uv run ruff check .` exits 0; confirm `uv run pytest tests/unit/test_001_quality_gate.py -v` passes (acceptance scenario 3)

**Checkpoint**: Quality gate active — lint + format enforced on every commit via pre-commit hooks.

---

## Phase 6: User Story 4 — Integration Test Execution (Priority: P3)

**Goal**: Developer selects integration tests by `@pytest.mark.llm` or `@pytest.mark.ms365` tag; tests skip gracefully with clear messages when credentials absent.

**Independent Test**: Run `uv run pytest tests/integration/ -m llm -v` with `ANTHROPIC_API_KEY` unset — must see SKIP (not FAIL) with message naming the missing variable.

> **TDD**: Write T016 first and confirm tests skip (not fail) before credentials are configured.

- [X] T016 [P] [US4] Write `tests/integration/test_001_setup_dev_env.py` — `@pytest.mark.llm test_llm_credential_accessible`: use `anthropic_api_key` fixture, assert key is non-empty string; `@pytest.mark.ms365 test_ms365_credentials_accessible`: use `ms365_credentials` fixture, assert all 4 keys present and non-empty; add a model output assertion helper (`assert len(result) > 0, f"Model returned: {result}"`) for future integration test pattern (acceptance scenario 3)
- [X] T017 [US4] Verify acceptance scenario 2 (LLM skip) — run `uv run pytest tests/integration/ -m llm -v` with `ANTHROPIC_API_KEY` unset; confirm pytest reports `SKIPPED` (not `FAILED`) and skip reason contains `"ANTHROPIC_API_KEY not set"`
- [X] T018 [US4] Verify acceptance scenario 2 (MS365 skip) — run `uv run pytest tests/integration/ -m ms365 -v` with MS365 vars unset; confirm pytest reports `SKIPPED` and skip reason lists each missing variable name

**Checkpoint**: Integration test infrastructure ready — credential-gated tests correctly skip when credentials absent.

---

## Phase 7: Polish & Cross-Cutting Concerns

**Purpose**: Final validation sweep across all acceptance criteria and success criteria.

- [X] T019 [P] Run the complete quality gate `uv run ruff check . && uv run black --check . && uv run pytest tests/unit/ -v` — confirm exit code 0 and runtime <30 s (SC-002, SC-003)
- [X] T020 [P] Validate `specs/001-setup-dev-env/quickstart.md` end-to-end — run each command in Steps 1-5 on current environment and verify output matches documented expectations; check all 5 success criteria (SC-001–SC-005) are verifiable from the guide
- [X] T021 Run `uv run pre-commit run --all-files` — confirm all hooks pass on all tracked files; fix any violations found

**Checkpoint**: All 4 user stories complete and verified. Quality gate active. Developer documentation accurate.

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (Phase 1)**: No dependencies — start immediately; T002 and T003 run in parallel
- **Foundational (Phase 2)**: Depends on T002 (pyproject.toml must exist before T004 extends it); T005 and T006 run in parallel after T004
- **US1 (Phase 3)**: Depends on Foundational completion — T007 and T008 run in parallel; T009 depends on T007+T008
- **US2 (Phase 4)**: Depends on US1 completion (test file from T007 is extended)
- **US3 (Phase 5)**: Depends on Foundational (needs uv install from T006); T012 and T013 run in parallel; T014 depends on T012; T015 depends on T014
- **US4 (Phase 6)**: Depends on Foundational (needs conftest.py from T005); T016 runs in parallel with other tasks; T017 and T018 depend on T016
- **Polish (Phase 7)**: Depends on all user story phases — T019 and T020 run in parallel; T021 depends on T019

### User Story Dependencies

- **US1 (P1)**: Starts after Foundational — no dependency on other stories
- **US2 (P2)**: Starts after US1 (extends US1 test file) — independently testable once T007 exists
- **US3 (P2)**: Starts after Foundational — independent of US1 and US2 (different files)
- **US4 (P3)**: Starts after Foundational — independent of US1, US2, US3

### TDD Order Within Each Story

1. Write test task first → confirm test FAILS
2. Implement configuration/files
3. Run test → confirm test PASSES
4. Proceed to next task

---

## Parallel Opportunities

### Phase 1 (2 parallel streams)

```text
Stream A: T001 → T002 (pyproject.toml skeleton)
Stream B: T001 → T003 (.gitignore)
```

### Phase 2 (after T004 completes)

```text
T004 (complete pyproject.toml) →
  Stream A: T005 (conftest.py)
  Stream B: T006 (uv sync verification)
```

### Phase 3 — US1 (2 parallel streams)

```text
Stream A: T007 (unit test file)
Stream B: T008 (.env.example)
Both → T009 (acceptance verification)
```

### Phase 5 — US3 (2 parallel streams)

```text
Stream A: T012 (.pre-commit-config.yaml) → T014 (pre-commit install) → T015 (format+lint)
Stream B: T013 (quality gate tests)
```

### Phase 6 — US4 (US3 parallel)

```text
US3 Stream A + T016 (integration test file) can run concurrently
T016 → T017 and T018 in parallel
```

---

## Implementation Strategy

### MVP First (User Story 1 Only) — 9 tasks

1. Complete Phase 1: Setup (T001–T003)
2. Complete Phase 2: Foundational (T004–T006) ⚠️ BLOCKS everything
3. Complete Phase 3: US1 (T007–T009)
4. **STOP and VALIDATE**: `uv run python -c "import anthropic; import pydantic; print('OK')"`
5. Share quickstart.md with team — onboarding is ready

### Incremental Delivery (all stories)

1. Setup + Foundational → project structure installed (9 tasks)
2. + US1 → developer onboarding working (MVP)
3. + US2 → unit test inner loop active
4. + US3 → quality gate + pre-commit hooks enforcing standards
5. + US4 → integration test infrastructure ready for first agent feature
6. + Polish → production-grade dev environment

### Single Developer Sequence

```text
Phase 1 → Phase 2 → Phase 3 (US1) → Phase 4 (US2) → Phase 5 (US3) → Phase 6 (US4) → Phase 7
```

---

## Notes

- TDD is mandatory per constitution Principle II — test tasks marked as TDD must fail before implementation
- `[P]` tasks operate on different files with no shared write dependencies
- Each user story phase produces an independently verifiable increment
- Commit after each completed checkpoint (not individual tasks)
- `tests/unit/test_001_setup_dev_env.py` follows the `test_NNN_feature_name.py` naming convention per constitution Principle II
- Pre-commit hooks (T014) must be installed before making any further commits to enforce the quality gate retroactively
