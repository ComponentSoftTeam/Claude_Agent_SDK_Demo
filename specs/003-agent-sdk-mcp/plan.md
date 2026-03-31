# Implementation Plan: Agent-Powered Chatbot with Tool Access

**Branch**: `003-agent-sdk-mcp` | **Date**: 2026-03-07 | **Spec**: [spec.md](spec.md)
**Input**: Feature specification from `/specs/003-agent-sdk-mcp/spec.md`

## Summary

Replace the existing `anthropic.AsyncAnthropic` direct-call pattern in `src/app.py` with `claude_agent_sdk.query()` (async AgentStream pattern), wiring in the eodhd, ms365, and mssql MCP servers and the `company_data` skill injected into the system prompt. Each agent turn streams four distinct Chainlit UI elements: a thinking indicator step, per-tool-call steps, per-tool-result steps, and a final message. Session history is managed via Agent SDK session IDs (`resume=` option) rather than a manual history list.

**Key constraint discovered in research**: Extended thinking (`max_thinking_tokens`) is incompatible with SDK streaming (`StreamEvent` emission). Extended thinking is therefore disabled to preserve the streaming requirement (FR-004, SC-005). This overrides spec CT-003.

## Technical Context

**Language/Version**: Python 3.12
**Primary Dependencies**: `claude-agent-sdk`, `chainlit>=2.10.0`, `anthropic`, `pydantic>=2.0`
**Storage**: No persistent storage — Chainlit in-memory session per tab; Agent SDK session persistence managed server-side
**Testing**: pytest + pytest-asyncio; `@pytest.mark.llm` for integration; `@pytest.mark.performance` for latency assertions
**Target Platform**: Linux server (WSL2 dev, Docker prod); WebSocket streaming via Chainlit
**Project Type**: Web application (chat UI — single container Chainlit)
**Performance Goals**: First stream event ≤ 3s (SC-005); typical tool-backed response ≤ 30s (SC-001); hard timeout 60s (FR-009)
**Constraints**: Extended thinking disabled (streaming incompatibility); eodhd free plan = 20 API calls/day; mssql and ms365 read-only; static system prompt ≤ 8 000 tokens (Constitution IV)
**Scale/Scope**: Single-user dev; Chainlit multi-tab session isolation for multi-user prod

## Constitution Check

*GATE: Must pass before implementation. Re-checked after Phase 1 design.*

| Principle | Status | Notes |
|---|---|---|
| I — Code Quality | PASS | ruff + black enforced; no TODOs at merge; all business-logic modules have unit test files |
| II — Testing Standards | PASS | TDD required; unit: `test_003_agent_sdk_mcp.py`; integration: `test_003_agent_sdk_mcp.py` with `@pytest.mark.llm`; LLM-as-judge for streaming output quality |
| III — UX Consistency | PASS | `AgentSession` Pydantic model; error messages with `[chatbot]` prefix; prompts in `src/prompts/`; streaming event contract in `contracts/` |
| IV — Performance | PASS | Performance goals documented above; no serial subagent calls (single agent, parallel tool calls managed by SDK); `claude-sonnet-4-6` model |
| V — Simplicity & Safety | PASS | Explicit `ALLOWED_TOOLS` list in `mcp_config.py`; all tools read-only; no `bypassPermissions`; no wildcard grants |

**Complexity Tracking**: No violations.

## Project Structure

### Documentation (this feature)

```text
specs/003-agent-sdk-mcp/
├── plan.md                           # This file
├── research.md                       # Phase 0 — all decisions resolved
├── data-model.md                     # Phase 1 — entities and state transitions
├── quickstart.md                     # Phase 1 — run and test guide
├── contracts/
│   └── agent-streaming-events.md    # Phase 1 — streaming event rendering contract
└── tasks.md                          # Phase 2 output (/speckit.tasks — not yet created)
```

### Source Code Changes

```text
src/
├── app.py                          # MODIFY — replace AsyncAnthropic with Agent SDK;
│                                   #   update on_chat_start (AgentSession),
│                                   #   on_message (query() + cl.Step streaming)
├── agents/
│   ├── __init__.py                 # NEW (empty)
│   └── mcp_config.py              # NEW — load_mcp_servers(), ALLOWED_TOOLS list
├── models/
│   └── chat.py                    # MODIFY — add AgentSession model
└── prompts/
    ├── __init__.py                 # MODIFY — add load_company_data_skill()
    ├── system_prompt.txt           # MODIFY — update base prompt for agent context
    └── company_data_skill.txt      # NEW — copy of SKILL.md content (injected at startup)

tests/
├── unit/
│   └── test_003_agent_sdk_mcp.py  # NEW — unit tests (no LLM calls)
└── integration/
    └── test_003_agent_sdk_mcp.py  # NEW — integration tests (@pytest.mark.llm)
```

**Structure Decision**: Single-project layout (Option 1). No new top-level directories needed; agent configuration goes in `src/agents/` per `app-features.md` project structure.

## Implementation Design

### `src/agents/mcp_config.py`

Responsibilities:
1. `load_mcp_servers(mcp_json_path: Path) -> dict[str, McpStdioServerConfig]` — reads `.mcp.json`, extracts `eodhd`, `ms365`, `mssql` entries, strips unsupported fields (`disabled`, `disabledTools`, `autoApprove`, `gallery`), returns the 3-entry dict.
2. `ALLOWED_TOOLS: list[str]` — module-level constant enumerating all permitted tool IDs (see research.md Decision 6).

### `src/models/chat.py` additions

Add `AgentSession` Pydantic model (see data-model.md). Keep `MessageTurn` and `ChatResponse` unchanged.

### `src/prompts/__init__.py` additions

Add `load_company_data_skill() -> str` — reads `src/prompts/company_data_skill.txt`.
Add `build_full_system_prompt() -> str` — concatenates `load_system_prompt()` + `"\n\n---\n\n"` + `load_company_data_skill()`.

### `src/app.py` changes

**`on_chat_start`**:
- Remove `_client` singleton (module-level `anthropic.AsyncAnthropic` instance removed)
- Build `AgentSession` with `system_prompt=build_full_system_prompt()`
- Store in `cl.user_session` under key `"agent_session"`

**`on_message`**:
- Retrieve `AgentSession` from `cl.user_session`
- Validate input (unchanged: `validate_message()`)
- Build `ClaudeAgentOptions`:
  - `model="claude-sonnet-4-6"`
  - `system_prompt=agent_session.system_prompt`
  - `mcp_servers=load_mcp_servers(MCP_JSON_PATH)`
  - `allowed_tools=ALLOWED_TOOLS`
  - `include_partial_messages=True`
  - If `agent_session.sdk_session_id`: add `resume=agent_session.sdk_session_id`
- Open `thinking_step = cl.Step(name="Thinking…", type="llm")` and `await thinking_step.send()`
- Iterate `async for sdk_msg in query(prompt=content, options=options):`
  - On `StreamEvent` `content_block_start(tool_use)`: close thinking step; open tool-call step
  - On `StreamEvent` `content_block_delta(input_json_delta)`: append to tool-call step content
  - On `StreamEvent` `content_block_stop` after tool_use: close tool-call step
  - On `ToolResultMessage`: open + close tool-result step with truncated summary
  - On `StreamEvent` `content_block_start(text)`: close thinking step (if still open); open `response_msg = cl.Message(content="")`; `await response_msg.send()`
  - On `StreamEvent` `content_block_delta(text_delta)`: `await response_msg.stream_token(text)`
  - On `ResultMessage`: capture `session_id`; `await response_msg.update()`
- Validate `ChatResponse(content=collected_content, ...)`
- Update `agent_session.sdk_session_id = captured_session_id`
- Store updated `agent_session` back in `cl.user_session`
- Error handling: `asyncio.timeout(60)`; clear `sdk_session_id` on timeout/service errors

### Model for agent

`claude-sonnet-4-6` — matches Lead Agent model in `app-features.md`.

### System prompt structure

```
{base system_prompt.txt content}

---

{company_data_skill.txt content}
```

Combined size: ~3 000 tokens (well under 8 000-token limit).

## Test Plan

### Unit tests (`tests/unit/test_003_agent_sdk_mcp.py`)

| Test ID | Covers | Description |
|---|---|---|
| T301 | `mcp_config.load_mcp_servers` | Returns exactly 3 servers; strips unsupported fields |
| T302 | `mcp_config.ALLOWED_TOOLS` | List is non-empty; all entries match `mcp__*` pattern; no write tools present |
| T303 | `AgentSession` model | Valid construction; blank system_prompt raises ValueError |
| T304 | `load_company_data_skill` | Returns non-empty string; raises FileNotFoundError if missing |
| T305 | `build_full_system_prompt` | Contains separator; contains both base and skill content |
| T306 | `validate_message` | Blank/whitespace → invalid; ≥4000 chars → char_warning |

### Integration tests (`tests/integration/test_003_agent_sdk_mcp.py`)

All marked `@pytest.mark.llm` and `@pytest.mark.asyncio`.

| Test ID | Covers | Description |
|---|---|---|
| T310 | FR-001 / SC-001 | Ask "What is the current share price of Apple?" — assert response contains a number and took < 30s |
| T311 | FR-004 / SC-004 | Measure time-to-first-stream-event — assert ≤ 3s (`@pytest.mark.performance`) |
| T312 | FR-004 | Ask a data question — assert tool-call step and tool-result step both appear in stream |
| T313 | FR-006 | Ask a follow-up question — assert agent references prior turn context |
| T314 | FR-005 | Simulate unavailable service — assert user-visible `[chatbot]` error message |
| T315 | FR-009 | Force timeout with a slow query mock — assert timeout message within 65s |
| T316 | FR-010 | Ask an unanswerable question — assert response acknowledges no live data |
| T317 | SC-005 | Two separate `cl.user_session` instances — assert no shared `sdk_session_id` |
