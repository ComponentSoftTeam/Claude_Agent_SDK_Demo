---

description: "Task list for Agent-Powered Chatbot with Tool Access"
---

# Tasks: Agent-Powered Chatbot with Tool Access

**Input**: Design documents from `/specs/003-agent-sdk-mcp/`
**Prerequisites**: plan.md, spec.md, research.md, data-model.md, contracts/agent-streaming-events.md, quickstart.md

**Tests**: Included — Constitution Principle II (TDD required) and plan.md Test Plan both mandate unit and integration tests.

**Organization**: Tasks are grouped by user story to enable independent implementation and testing of each story.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependencies)
- **[Story]**: Which user story this task belongs to (US1, US2)

---

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: Add missing dependency and create the new package structure.

- [X] T001 Verify `claude-agent-sdk` is declared in `pyproject.toml` and run `uv sync` to install it
- [X] T002 [P] Create `src/agents/__init__.py` as an empty package file

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Core infrastructure that MUST be complete before any user story implementation can begin — MCP configuration, session model, and system prompt assembly.

**CRITICAL**: No user story work can begin until this phase is complete.

- [X] T003 Create `src/agents/mcp_config.py`: implement `load_mcp_servers(mcp_json_path: Path) -> dict[str, McpStdioServerConfig]` reading `.mcp.json`, filtering to the `eodhd`, `ms365`, and `mssql` entries, stripping unsupported fields (`disabled`, `disabledTools`, `autoApprove`, `gallery`)
- [X] T004 Add `ALLOWED_TOOLS: list[str]` constant to `src/agents/mcp_config.py` with all read-only tool IDs: 13 eodhd tools (`mcp__eodhd__get_stocks_from_search` … `mcp__eodhd__retrieve_description_by_id`), 13 ms365 read-only tools (`mcp__ms365__list-accounts` … `mcp__ms365__search-query`), 5 mssql tools (`mcp__mssql__describe_table` … `mcp__mssql__read_query`) — see research.md Decision 6 for full list
- [X] T005 [P] Add `AgentSession` Pydantic model to `src/models/chat.py`: fields `system_prompt: str` (non-empty, validated by `prompt_must_not_be_blank`) and `sdk_session_id: str | None = None`; keep existing `MessageTurn` and `ChatResponse` unchanged
- [X] T006 [P] Create `src/prompts/company_data_skill.txt` by copying content from `.claude/skills/company_data/SKILL.md`
- [X] T007 Add `load_company_data_skill() -> str` (reads `src/prompts/company_data_skill.txt`) and `build_full_system_prompt() -> str` (concatenates `load_system_prompt()` + `"\n\n---\n\n"` + `load_company_data_skill()`) to `src/prompts/__init__.py`
- [X] T008 [P] Update `src/prompts/system_prompt.txt` for agent context: add brief guidance that the assistant has access to financial data (eodhd), email (ms365), and order/CRM (mssql) tools and should use them to answer data-backed questions

**Checkpoint**: Foundation ready — agent config, session model, and prompt assembly are complete.

---

## Phase 3: User Story 1 — Ask Questions Backed by Live Data (Priority: P1) — MVP

**Goal**: Replace the `anthropic.AsyncAnthropic` direct call with the Agent SDK so the chatbot can autonomously query eodhd, ms365, and mssql tools and return grounded answers. Session history is managed via Agent SDK `resume=` rather than a manual history list.

**Independent Test**: Ask `"What is the current share price of Apple?"` — the chatbot must return a specific, sourced price (not a disclaimer) in under 30 seconds.

### Tests for User Story 1

> **Write these tests FIRST, verify they FAIL before implementation**

- [X] T009 [P] [US1] Write unit tests T301-T306 in `tests/unit/test_003_agent_sdk_mcp.py`:
  - T301: `load_mcp_servers` returns exactly 3 servers; returned dicts contain no `disabled`/`disabledTools`/`autoApprove`/`gallery` keys
  - T302: `ALLOWED_TOOLS` is non-empty; all entries match `mcp__*` pattern; none are write tools
  - T303: `AgentSession` constructs with valid `system_prompt`; blank/whitespace `system_prompt` raises `ValueError`
  - T304: `load_company_data_skill` returns non-empty string; raises `FileNotFoundError` if file missing
  - T305: `build_full_system_prompt` result contains `"---"` separator; contains both base prompt content and skill content
  - T306: `validate_message` (existing) returns invalid for blank/whitespace; sets `char_warning=True` for input ≥ 4 000 chars
- [X] T010 [P] [US1] Write integration tests T310–T316 and SC-002 coverage in `tests/integration/test_003_agent_sdk_mcp.py` (all `@pytest.mark.llm @pytest.mark.asyncio`):
  - T310: Ask `"What is the current share price of Apple?"` — assert response contains a number and took < 30s (FR-001, SC-001)
  - T310b: Ask `"Find emails from john@example.com"` — assert ms365 tool was called and response contains email-related content (FR-002, SC-002)
  - T310c: Ask `"What tables are in the orders database?"` — assert mssql tool was called and response lists at least one table name (FR-003, SC-002)
  - T313: Ask a follow-up question in the same session — assert `sdk_session_id` is non-empty and reused on second turn; use `claude_judge_client` to verify the response is contextually relevant to the prior turn (FR-006; LLM-as-judge required — non-deterministic quality assertion per Constitution Principle II)
  - T314: Simulate unavailable service (mock `anthropic.APIStatusError`) — assert user-visible `[chatbot]` error message and `sdk_session_id` cleared (FR-005)
  - T315: Force timeout via slow mock — assert `[chatbot]` timeout message appears within 65s and `sdk_session_id` cleared (FR-009)
  - T316: Ask `"What is the GDP of Mars?"` — assert response acknowledges no live data; use `claude_judge_client` to verify the response is honest and does not hallucinate an answer (FR-010; LLM-as-judge required — non-deterministic quality assertion per Constitution Principle II)

### Implementation for User Story 1

- [X] T011 [US1] Modify `on_chat_start` in `src/app.py`: remove module-level `anthropic.AsyncAnthropic` singleton; build `AgentSession(system_prompt=build_full_system_prompt())`; store it in `cl.user_session["agent_session"]`
- [X] T012 [US1] Implement the agent query loop in `on_message` in `src/app.py`: (1) add module-level constant `MCP_JSON_PATH = Path(__file__).parent.parent / ".mcp.json"` (import `pathlib.Path`); (2) retrieve `AgentSession` from `cl.user_session`; (3) call `validate_message()`; (4) build `ClaudeAgentOptions(model="claude-sonnet-4-6", system_prompt=agent_session.system_prompt, mcp_servers=load_mcp_servers(MCP_JSON_PATH), allowed_tools=ALLOWED_TOOLS, include_partial_messages=True)` — add `resume=agent_session.sdk_session_id` if it is set; (5) iterate `async for sdk_msg in query(prompt=content, options=options)` inside `asyncio.timeout(60)`
- [X] T013 [US1] Add session capture and ChatResponse validation to `on_message` in `src/app.py`: on `ResultMessage`, capture `session_id` and set `agent_session.sdk_session_id`; collect final answer text; validate `ChatResponse(content=collected_content, role="assistant", turn_index=...)`; store updated `agent_session` back in `cl.user_session`
- [X] T014 [US1] Add error handling to `on_message` in `src/app.py`: `asyncio.TimeoutError` → send `cl.Message("[chatbot] The request timed out after 60 seconds. Please try again.")` + clear `sdk_session_id`; `anthropic.APIStatusError` / `APIConnectionError` → send `cl.Message("[chatbot] The AI service is currently unavailable. Please try again.")` + clear `sdk_session_id`; generic `Exception` → send `cl.Message("[chatbot] Something went wrong. Please try again.")`

**Checkpoint**: User Story 1 is fully functional and independently testable — the chatbot retrieves live data and returns grounded answers.

---

## Phase 4: User Story 2 — Transparent Streaming of Thinking, Tool Calls, and Results (Priority: P2)

**Goal**: Render each Agent SDK event type as a distinct Chainlit UI element: a `cl.Step` thinking indicator, per-tool-call `cl.Step`, per-tool-result `cl.Step`, and a `cl.Message` for the final answer, in the order guaranteed by the streaming event contract.

**Independent Test**: Ask a data-intensive question and confirm that a thinking step, a named tool-call step, a tool-result step, and the final text message each appear separately and in order in the chat stream.

### Tests for User Story 2

> **Write these tests FIRST, verify they FAIL before implementation**

- [X] T015 [P] [US2] Write integration tests T311, T312, T317 in `tests/integration/test_003_agent_sdk_mcp.py` (all `@pytest.mark.llm @pytest.mark.asyncio`):
  - T311: Measure time from message submission to first stream event — assert ≤ 3s; mark `@pytest.mark.performance` (SC-004)
  - T312: Ask a data-backed question — assert a tool-call `cl.Step` and a tool-result `cl.Step` both appear in the stream before the final `cl.Message`; assert their order matches the contract (thinking → tool-call → tool-result → answer) (FR-004)
  - T317: Construct two independent `AgentSession` objects (simulate two browser tabs) — assert each has `sdk_session_id=None` at construction and that updating one does not affect the other (SC-005)
  - **Note**: T311 and T312 are structural/timing assertions (deterministic). T317 is a model-level isolation check (deterministic). No LLM-as-judge needed in this phase — qualitative assertions are handled in T010 (T313, T316).

### Implementation for User Story 2

- [X] T016 [US2] Add thinking step rendering to `on_message` in `src/app.py`: open `thinking_step = cl.Step(name="Thinking…", type="llm")` and `await thinking_step.send()` before entering the `query()` iteration; close `thinking_step` when the first `StreamEvent` `content_block_start` is received (whether `tool_use` or `text`)
- [X] T017 [US2] Add tool-call step rendering to `on_message` in `src/app.py`: on `StreamEvent` `content_block_start` where `content_block.type == "tool_use"`, open `cl.Step(name=tool_name, type="tool")`; accumulate `input_json_delta` content formatted as `"Tool: {tool_name}\nInputs: {accumulated_json}"`; close the step on `content_block_stop` following a `tool_use` block
- [X] T018 [US2] Add tool-result step rendering to `on_message` in `src/app.py`: on `ToolResultMessage`, open and immediately close a `cl.Step(name=f"{tool_name} result", type="tool")` with content set to the first 500 characters of the result followed by `"… [truncated]"` if the full content exceeds 500 characters
- [X] T019 [US2] Add final answer streaming to `on_message` in `src/app.py`: on `StreamEvent` `content_block_start` where `content_block.type == "text"`, open `response_msg = cl.Message(content="")` and `await response_msg.send()`; stream tokens via `await response_msg.stream_token(delta.text)` on each `text_delta`; call `await response_msg.update()` on `ResultMessage`
- [X] T020 [US2] Add error event rendering per contract to `on_message` in `src/app.py`: when a tool result contains an error indicator, render the tool-result step with status error and content `"[chatbot] {tool_name} returned an error — proceeding with available data."`; if `collected_content` is empty after the stream ends, send `cl.Message("[chatbot] An unexpected response was received. Please try again.")`

**Checkpoint**: User Stories 1 and 2 are both complete — the chatbot retrieves live data and renders all four streaming event types as distinct UI elements.

---

## Phase 5: Polish & Cross-Cutting Concerns

**Purpose**: Code quality, verification, and end-to-end validation across all stories.

- [X] T021 [P] Run `ruff check .` and `black --check .` on all modified/new files (`src/app.py`, `src/agents/mcp_config.py`, `src/models/chat.py`, `src/prompts/__init__.py`, `src/prompts/company_data_skill.txt`); fix any lint or formatting issues
- [X] T022 [P] Verify `ALLOWED_TOOLS` in `src/agents/mcp_config.py` matches `.mcp.json` — confirm no write tools are included and no tools listed as `disabledTools` in `.mcp.json` appear in the list
- [X] T023 Run full test suite: `uv run pytest tests/unit/test_003_agent_sdk_mcp.py -v` then `uv run pytest tests/integration/test_003_agent_sdk_mcp.py -v -m llm`
- [ ] T024 Validate against quickstart.md: start the chatbot with `uv run chainlit run src/app.py --host 0.0.0.0 --port 8000` and verify each of the three quickstart queries (`"What is the current share price of Apple?"`, `"Find emails from john@example.com"`, `"What tables are in the orders database?"`) produces a thinking step, tool-call step, tool-result step, and final answer in the correct order

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (Phase 1)**: No dependencies — start immediately
- **Foundational (Phase 2)**: Depends on Phase 1 — BLOCKS all user stories
- **User Story 1 (Phase 3)**: Depends on Phase 2 — write tests first (T009, T010), then implement
- **User Story 2 (Phase 4)**: Depends on Phase 3 being complete — streaming rendering extends the same `on_message` handler
- **Polish (Phase 5)**: Depends on Phase 4

### User Story Dependencies

- **US1 (P1)**: Depends only on Foundational phase — independently testable
- **US2 (P2)**: Extends the US1 `on_message` implementation — US1 must be complete first (same file; streaming rendering layers on top of the working query loop)

### Within Each User Story

- Tests (T009, T010, T015) MUST be written and MUST FAIL before implementation tasks
- Foundation model/config before app.py changes
- Session capture (T013) after basic query loop (T012)
- Streaming steps (T016-T020) after session and error handling are stable

### Parallel Opportunities

Within Phase 2:
- T005 (AgentSession model) and T006 (company_data_skill.txt) and T008 (system_prompt.txt) can run in parallel with T003/T004

Within Phase 3:
- T009 (unit tests) and T010 (integration tests) can be written in parallel

Within Phase 5:
- T021 (lint) and T022 (ALLOWED_TOOLS verification) can run in parallel

---

## Parallel Example: Phase 2

```bash
# These three tasks can run simultaneously (different files):
Task T005: Add AgentSession to src/models/chat.py
Task T006: Create src/prompts/company_data_skill.txt
Task T008: Update src/prompts/system_prompt.txt

# Then sequentially:
Task T003: Create src/agents/mcp_config.py (load_mcp_servers)
Task T004: Add ALLOWED_TOOLS to src/agents/mcp_config.py
Task T007: Add load_company_data_skill + build_full_system_prompt to src/prompts/__init__.py
```

## Parallel Example: Phase 3 (test writing)

```bash
# Write both test files simultaneously:
Task T009: Write unit tests T301-T306 in tests/unit/test_003_agent_sdk_mcp.py
Task T010: Write integration tests T310/T313-T316 in tests/integration/test_003_agent_sdk_mcp.py
```

---

## Implementation Strategy

### MVP First (User Story 1 Only)

1. Complete Phase 1: Setup
2. Complete Phase 2: Foundational (CRITICAL — blocks all stories)
3. Write tests T009, T010 — verify they FAIL
4. Complete Phase 3: User Story 1 (T011–T014)
5. **STOP and VALIDATE**: Run `uv run pytest tests/unit/test_003_agent_sdk_mcp.py -v`; ask `"What is the current share price of Apple?"` and verify a grounded answer
6. Merge/demo MVP if ready

### Incremental Delivery

1. Complete Setup + Foundational → foundation ready
2. Add User Story 1 → independently testable → demo (MVP: live data answers work)
3. Add User Story 2 → independently testable → demo (streaming transparency visible)
4. Polish → production-ready

---

## Notes

- `[P]` tasks operate on different files with no cross-dependencies
- `[Story]` label maps each task to its user story for traceability
- Extended thinking is DISABLED (streaming incompatibility per research.md Decision 2) — do not add `max_thinking_tokens` to `ClaudeAgentOptions`
- The `company_data` skill is sourced from `.claude/skills/company_data/SKILL.md` — do not hard-code its content
- MCP server definitions come from `.mcp.json` (single source of truth) — do not duplicate in Python
- All tools in `ALLOWED_TOOLS` must be read-only (FR-007, FR-008, Constitution Principle V)
- Commit after each completed task or logical group before moving to the next
- Stop at each checkpoint to validate the story independently before proceeding
