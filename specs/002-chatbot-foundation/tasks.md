# Tasks: Basic Chatbot Foundation

**Input**: Design documents from `specs/002-chatbot-foundation/`
**Prerequisites**: [plan.md](./plan.md), [spec.md](./spec.md), [research.md](./research.md), [data-model.md](./data-model.md), [contracts/chat-session.md](./contracts/chat-session.md), [quickstart.md](./quickstart.md)

**TDD**: Tests are MANDATORY per Constitution Principle II. All test tasks marked (TDD RED) MUST be written and confirmed failing BEFORE implementing the corresponding task.

**Organization**: Tasks are grouped by user story to enable independent implementation and testing of each story.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no incomplete dependencies)
- **[Story]**: User story this task belongs to (US1, US2, US3)

---

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: Project structure, dependencies, and environment configuration.

- [X] T001 Create directory structure: `src/models/`, `src/prompts/`, `src/agents/`, `tests/unit/`, `tests/integration/` per plan.md
- [X] T001b [P] Create `src/agents/__init__.py` as an empty file — establishes the extension point for future agent specs per FR-010 and plan.md Project Structure
- [X] T002 [P] Add runtime dependencies to `pyproject.toml`: `uv add chainlit anthropic "pydantic>=2"`
- [X] T002b [P] Add test/dev dependencies to `pyproject.toml`: `uv add --dev pytest pytest-asyncio pytest-claude-agent-sdk`; confirm `from pytest_claude_agent_sdk import claude_judge_client` imports without error
- [X] T003 [P] Create `.env.example` at repo root with `ANTHROPIC_API_KEY=sk-ant-...` placeholder

**Checkpoint**: Directory structure (including `src/agents/`) exists; all runtime and dev dependencies installable via `uv sync`; `claude_judge_client` importable.

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Pydantic models and system prompt — used by all user stories. Must be complete before any story begins.

**⚠️ CRITICAL**: No user story work can begin until this phase is complete.

> **TDD**: Write and run T004 first — confirm it FAILS — then implement T005.

- [X] T004 Write failing unit tests for `ChatResponse` and `MessageTurn` Pydantic v2 models in `tests/unit/test_002_chatbot_foundation.py` (TDD RED — tests must fail before T005)
- [X] T005 [P] Implement `ChatResponse` and `MessageTurn` Pydantic v2 models in `src/models/chat.py` (fields, validators per data-model.md — makes T004 pass)
- [X] T006 [P] Create static system prompt at `src/prompts/system_prompt.txt` (defines the assistant's persona and behaviour)
- [X] T007 Write failing unit test for `load_system_prompt()` function in `tests/unit/test_002_chatbot_foundation.py` (TDD RED — must fail before T008)
- [X] T008 Implement `load_system_prompt()` function in `src/prompts/__init__.py` (reads `system_prompt.txt` once at import; raises `FileNotFoundError` if missing — makes T007 pass)
- [X] T009 Run `cd src && uv run pytest ../tests/unit/test_002_chatbot_foundation.py -v` — confirm all Phase 2 unit tests pass (GREEN gate before Phase 3)

**Checkpoint**: `src/models/chat.py` and `src/prompts/` complete; `claude_judge_client` importable; all Phase 2 unit tests green. User story work may now begin.

---

## Phase 3: User Story 1 — Start a Conversation (Priority: P1) 🎯 MVP

**Goal**: User opens the app in a browser, types a message, and receives a streaming AI response.

**Independent Test**: Open browser → navigate to `http://localhost:8000` → interface loads within 5 s → type "Hello" → streaming tokens appear within 15 s.

### Tests for User Story 1 (TDD RED — write before implementation)

> **NOTE: Write these tests FIRST and confirm they FAIL before starting T013.**
> US1 integration tests use the **Playwright MCP server** (`mcp__microsoft_playwright-mcp__*` tools) to drive a real browser against the running Chainlit app. Start the app on port 8000 before running these tests.

- [X] T010 [US1] Write failing unit tests for input validation: (a) empty string rejected, (b) whitespace-only rejected, (c) `len(content) >= 4000` returns `char_warning=True` from validation helper in `tests/unit/test_002_chatbot_foundation.py` (TDD RED)
- [X] T011 [US1] Write failing Playwright E2E test: navigate to `http://localhost:8000` → assert chat input element is present within 5 s → assert page title/heading is visible in `tests/integration/test_002_e2e.py` (TDD RED — uses `browser_navigate`, `browser_snapshot` — `@pytest.mark.playwright @pytest.mark.asyncio`, SC-001)
- [X] T012 [P] [US1] Write failing Playwright E2E test: type "Hello" into chat input → submit → assert streaming tokens appear progressively in the message list within 15 s in `tests/integration/test_002_e2e.py` (TDD RED — uses `browser_fill_form`, `browser_type`, `browser_wait_for`, `browser_snapshot` — `@pytest.mark.playwright @pytest.mark.llm @pytest.mark.asyncio`, SC-002)

### Implementation for User Story 1

- [X] T013 [US1] Implement `@cl.on_chat_start` handler in `src/app.py`: load system prompt via `load_system_prompt()`, initialise `history = []` in `cl.user_session`
- [X] T014 [US1] Implement input validation helpers in `src/app.py`: reject empty/whitespace messages (FR-009), set `char_warning` flag when `len(content) >= 4000` (FR-011)
- [X] T015 [US1] Implement `@cl.on_message` handler skeleton in `src/app.py`: retrieve `history`, append user `MessageTurn`, create `cl.Message(content="")` for streaming
- [X] T016 [US1] Add `AsyncAnthropic` streaming call inside `@cl.on_message` in `src/app.py`: `async with client.messages.stream(model="claude-sonnet-4-6", system=..., messages=history)` → `async for text in stream.text_stream: await response_msg.stream_token(text)`
- [X] T017 [US1] Wrap streaming call in `asyncio.wait_for(timeout=30)` in `src/app.py` and call `await response_msg.update()` on success (FR-006, clarification Q2)
- [X] T018 [US1] Append assistant `MessageTurn` to `history` and save back to `cl.user_session` in `src/app.py` (FR-005)
- [X] T019 [US1] Add inline 4 000-character warning note to response message when `char_warning` is set in `src/app.py` (FR-011)
- [X] T020 [US1] Run unit tests and Playwright UI load test (app must be running on port 8000): `cd src && uv run pytest ../tests/unit/test_002_chatbot_foundation.py ../tests/integration/test_002_e2e.py -m "playwright and not llm" -v` — confirm T010/T011 green (SC-001)
- [X] T021 [US1] Run full Playwright + LLM streaming test (app must be running on port 8000): `cd src && uv run pytest ../tests/integration/test_002_e2e.py -m "playwright and llm" -v` — confirm T012 green (SC-002)

**Checkpoint**: User Story 1 fully functional. App launches; user can type a message; response streams token-by-token within 15 s. **MVP deliverable — can be demonstrated independently.**

---

## Phase 4: User Story 2 — Multi-Turn Context (Priority: P2)

**Goal**: User sends multiple messages in one session; the assistant remembers prior context and responds accordingly.

**Independent Test**: Send "My favourite colour is blue." → receive any response → send "What is my favourite colour?" → assert assistant references "blue".

### Tests for User Story 2 (TDD RED — write before implementation)

> **NOTE: Write these tests FIRST and confirm they FAIL before starting T022.**

- [X] T022 [US2] Write failing integration test: two-turn conversation where second response demonstrates context from first turn in `tests/integration/test_002_chatbot_foundation.py` (TDD RED — `@pytest.mark.llm @pytest.mark.asyncio`) — use `claude_judge_client` for quality assertion (SC-003)
- [X] T023 [US2] Write failing unit test: after two turns, `cl.user_session["history"]` contains exactly 4 `MessageTurn` entries (2 user + 2 assistant) in `tests/unit/test_002_chatbot_foundation.py` (TDD RED)

### Implementation for User Story 2

- [X] T024 [US2] Verify `history` list in `src/app.py` correctly accumulates all turns (user + assistant) per session — no state leak across sessions (FR-004, FR-005)
- [X] T026 [US2] Run `cd src && uv run pytest ../tests/unit/test_002_chatbot_foundation.py::test_history_accumulation -v` — confirm T023 green
- [X] T027 [US2] Run `cd src && uv run pytest ../tests/integration/test_002_chatbot_foundation.py -m "llm" -k "multi_turn" -v` — confirm T022 green (SC-003: 100% context retention)

**Checkpoint**: User Stories 1 AND 2 independently functional. Multi-turn conversation works end-to-end.

---

## Phase 5: User Story 3 — Graceful Error Feedback (Priority: P3)

**Goal**: All error conditions (service down, timeout, empty/malformed response) produce a human-readable `[chatbot] ... Please try again.` message and re-enable the input field.

**Independent Test**: Simulate each of the 4 error conditions defined in `contracts/chat-session.md`; verify the exact error message format appears and the input field is re-enabled.

### Tests for User Story 3 (TDD RED — write before implementation)

> **NOTE: Write these tests FIRST and confirm they FAIL before starting T032.**

- [X] T028 [US3] Write failing unit tests for all 4 error message templates (service unavailable, timeout, malformed response, generic) in `tests/unit/test_002_chatbot_foundation.py` — assert format `"[chatbot] ... Please try again."` (TDD RED — no LLM calls)
- [X] T029 [US3] Write failing integration test: `anthropic.APIConnectionError` raised → error message displayed in `tests/integration/test_002_chatbot_foundation.py` (TDD RED — mock the API call — `@pytest.mark.asyncio`)
- [X] T030 [P] [US3] Write failing integration test: `asyncio.TimeoutError` triggered at 30 s → timeout error message displayed in `tests/integration/test_002_chatbot_foundation.py` (TDD RED — mock timeout — `@pytest.mark.asyncio`)
- [X] T031 [P] [US3] Write failing integration test: streaming completes with empty `content` → malformed-response error displayed in `tests/integration/test_002_chatbot_foundation.py` (TDD RED — `@pytest.mark.asyncio`)

### Implementation for User Story 3

- [X] T032 [US3] Add `except anthropic.APIStatusError, anthropic.APIConnectionError` handler in `src/app.py` — send `"[chatbot] The AI service is currently unavailable. Please try again."` via `cl.Message(...).send()` (FR-007, FR-008)
- [X] T033 [US3] Add `except asyncio.TimeoutError` handler in `src/app.py` — send `"[chatbot] The request timed out after 30 seconds. Please try again."` (FR-007, clarification Q2)
- [X] T034 [US3] Add post-stream `ChatResponse` validation in `src/app.py`: if `content.strip() == ""` send `"[chatbot] An unexpected response was received. Please try again."` (clarification Q5)
- [X] T035 [US3] Add bare `except Exception` fallback handler in `src/app.py` — send `"[chatbot] Something went wrong. Please try again."` (FR-007, FR-008)
- [X] T036 [US3] Confirm failed turns are NOT appended to `history` in all error paths in `src/app.py`
- [X] T037 [US3] Run `cd src && uv run pytest ../tests/unit/test_002_chatbot_foundation.py -k "error" -v` — confirm T028 green
- [X] T038 [US3] Run `cd src && uv run pytest ../tests/integration/test_002_chatbot_foundation.py -k "error" -v` — confirm T029/T030/T031 green (SC-004)

**Checkpoint**: All 3 user stories independently functional. All error paths produce correct messages. Full feature complete.

---

## Phase 6: Polish & Cross-Cutting Concerns

**Purpose**: Quality gates, observability markers, and final validation.

- [X] T039 [P] Add `@pytest.mark.performance` to the app load-time assertion test in `tests/integration/test_002_e2e.py` (SC-001: < 5 s load) per Constitution Principle IV
- [X] T040 [P] Confirm all LLM integration tests in `tests/integration/test_002_chatbot_foundation.py` and `tests/integration/test_002_e2e.py` have both `@pytest.mark.llm` and `@pytest.mark.asyncio` markers per Constitution Principle II
- [X] T041 [P] Add `@pytest.mark.asyncio` to all async unit tests in `tests/unit/test_002_chatbot_foundation.py` (pytest-asyncio compliance)
- [X] T042 Run full quality gate: `cd src && uv run pytest ../tests/unit/ -v && uv run ruff check . && uv run black --check .` — all must pass (Constitution Principle I)
- [ ] T043 Follow `specs/002-chatbot-foundation/quickstart.md` end-to-end on a clean shell: install → configure → run → send 3 messages — confirm < 10 min and all steps succeed (SC-005)

---

## Dependencies & Execution Order

### Phase Dependencies

- **Phase 1 (Setup)**: No dependencies — start immediately
- **Phase 2 (Foundational)**: Requires Phase 1 complete — **BLOCKS all user stories**
- **Phase 3 (US1)**: Requires Phase 2 complete — delivers MVP
- **Phase 4 (US2)**: Requires Phase 2 complete — may begin in parallel with Phase 3 after T009 passes
- **Phase 5 (US3)**: Requires Phase 2 complete — may begin in parallel with Phases 3 and 4
- **Phase 6 (Polish)**: Requires all user story phases complete

### User Story Dependencies

- **User Story 1 (P1)**: Foundational complete → T010–T021
- **User Story 2 (P2)**: Foundational complete → T022–T027 (US2 does NOT depend on US1 completing, but shares `src/app.py` so serialize by default)
- **User Story 3 (P3)**: Foundational complete + US1 error paths scaffolded (T015–T017) → T028–T038

### Within Each User Story

1. Write and confirm ALL TDD RED tests fail
2. Implement code until tests turn GREEN
3. Run full unit suite before moving to next story
4. Only merge after integration tests pass

### Parallel Opportunities

- T002 and T003 can run in parallel (Phase 1)
- T005 and T006 can run in parallel (different files: `src/models/chat.py` vs `src/prompts/system_prompt.txt`)
- T010, T011, T012 test-writing tasks can be partially parallelized (different test functions in same file — serialize writes, parallelize thinking)
- T029, T030, T031 can be written in parallel (separate test functions)
- T039, T040, T041 polish markers are independent file edits — run in parallel

---

## Parallel Example: Phase 2

```
# Can run simultaneously:
Task A: Implement ChatResponse + MessageTurn models in src/models/chat.py  (T005)
Task B: Create system prompt at src/prompts/system_prompt.txt              (T006)
```

## Parallel Example: User Story 1 Playwright Tests

```
# T011 and T012 can be written in parallel (separate test functions, same file).
# Both live in tests/integration/test_002_e2e.py and require the Chainlit app running:
#   uv run chainlit run src/app.py --port 8000

Task A: Playwright UI load test — browser_navigate + browser_snapshot (T011, no LLM)
Task B: Playwright streaming test — browser_fill_form + browser_wait_for (T012, LLM call)

# Run non-LLM Playwright tests first (fast):
#   uv run pytest tests/integration/test_002_e2e.py -m "playwright and not llm" -v
# Then run LLM tests separately (slow, costs tokens):
#   uv run pytest tests/integration/test_002_e2e.py -m "playwright and llm" -v
```

## Parallel Example: User Story 3 Tests

```
# Can write these test stubs simultaneously (different functions, same file):
Task A: Integration test for APIConnectionError path   (T029)
Task B: Integration test for asyncio.TimeoutError path (T030)
Task C: Integration test for empty response path       (T031)
```

---

## Implementation Strategy

### MVP First (User Story 1 Only)

1. Complete Phase 1: Setup
2. Complete Phase 2: Foundational (CRITICAL — blocks all stories)
3. Complete Phase 3: User Story 1
4. **STOP and VALIDATE**: App runs, message sends, tokens stream, LLM responds
5. Demo / deploy

### Incremental Delivery

1. Setup + Foundational → skeleton ready
2. US1 complete → working chatbot (MVP) ✅
3. US2 complete → multi-turn conversation ✅
4. US3 complete → production-grade error handling ✅
5. Polish → all quality gates green ✅

---

## Notes

- `[P]` = parallelisable (different files, no blocking dependencies)
- `[USn]` = maps to User Story n for traceability
- Constitution Principle II mandates TDD: every test task MUST precede its implementation task
- `@pytest.mark.llm` is required on all tests that call a live LLM — see Principle II
- `claude_judge_client` must be used for SC-003 (context retention cannot be deterministically asserted)
- Do NOT merge unless `ruff check .` and `black --check .` both pass (Principle I)
- Failed turns must never enter `history` (tested by T036)
