# Research: Agent-Powered Chatbot with Tool Access

**Feature**: `003-agent-sdk-mcp` | **Date**: 2026-03-07

---

## Decision 1: Agent SDK entry point — `query()` with `ClaudeAgentOptions`

**Decision**: Use `claude_agent_sdk.query()` (async generator) with `ClaudeAgentOptions`.

**Rationale**: The SDK's public async API is `query()`, not `run()`. It returns an async generator yielding `StreamEvent`, `AssistantMessage`, `ToolResultMessage`, and `ResultMessage` objects. `ClaudeAgentOptions` is the configuration class for model, tools, MCP servers, system prompt, and streaming settings.

**Alternatives considered**: Raw `anthropic.AsyncAnthropic` (rejected — loses agent loop, multi-turn tool orchestration, and MCP integration); custom tool loop (rejected — duplicates SDK responsibility).

---

## Decision 2: Streaming enabled, extended thinking DISABLED

**Decision**: Set `include_partial_messages=True`. Do NOT set `max_thinking_tokens`.

**Rationale**: SDK documentation explicitly states: "Extended thinking, when you explicitly set `max_thinking_tokens`, causes `StreamEvent` messages to not be emitted." Since FR-004 and SC-005 require streaming event output (first event within 3 seconds), enabling extended thinking would silently break streaming. Streaming is P2 and a measurable success criterion. Extended thinking is therefore excluded.

**Impact on spec**: This overrides the clarification Q4 answer ("extended thinking enabled, budget_tokens ≤ 8 000"). That answer was given before discovering the SDK incompatibility. The spec's CT-003 must be updated in the next spec revision to reflect this constraint. The plan and implementation proceed with extended thinking disabled.

**Alternatives considered**: Extended thinking with polling for `ResultMessage` only (rejected — violates SC-005 "≤ 3 second first event" and FR-004 streaming requirement); adaptive thinking (rejected — same limitation applies).

---

## Decision 3: Streaming event handling — `StreamEvent` + `ToolResultMessage`

**Decision**: Handle the following SDK message types to implement the 4-step Chainlit rendering:

| SDK event | What it signals | Chainlit rendering |
|---|---|---|
| `on_message` starts | Agent begins working | Open `cl.Step(name="Thinking…", type="llm")` |
| `StreamEvent` `content_block_start(type=tool_use)` | Tool call begins | Close thinking step; open `cl.Step(name=tool_name, type="tool")` |
| `StreamEvent` `content_block_delta(input_json_delta)` | Tool input streaming | Append to tool step content |
| `StreamEvent` `content_block_stop` after tool_use | Tool call sent | Close tool step (pending status) |
| `ToolResultMessage` | Tool execution completed | New `cl.Step(name=f"{tool_name} result", type="tool")` showing summary |
| `StreamEvent` `content_block_start(type=text)` | Final answer begins | Switch to streaming into `cl.Message` |
| `StreamEvent` `content_block_delta(text_delta)` | Final text tokens | `response_msg.stream_token(text)` |
| `ResultMessage` | Agent done | `response_msg.update()` |

**Rationale**: This maps cleanly onto the 4 event types from FR-004 and uses the idiomatic `cl.Step` pattern for agentic Chainlit UIs.

**Alternatives considered**: Single flat `cl.Message` (rejected — violates FR-004 distinct event types); only tool-start steps with no result steps (rejected — violates FR-004 item 3).

---

## Decision 4: Session history — Agent SDK `session_id` + `resume`

**Decision**: Replace the manual `history: list[MessageTurn]` with Agent SDK session persistence. Store `sdk_session_id: str | None` in Chainlit user session. On each message, pass `resume=sdk_session_id` to `ClaudeAgentOptions` if a session exists. Capture the new `session_id` from any returned message that has a `session_id` attribute.

**Rationale**: The Agent SDK manages conversation context internally via sessions. Manual history construction is both redundant and error-prone when using the Agent SDK's own multi-turn management. The `resume` option ensures the agent has full context from prior turns.

**Alternatives considered**: Keep manual history list and pass as `messages` parameter (rejected — Agent SDK `query()` takes a `prompt` string, not a messages list; session resume is the correct pattern); discard history per turn (rejected — violates FR-006).

---

## Decision 5: MCP server configuration — loaded from `.mcp.json` at startup, filtered to 3 servers

**Decision**: At startup, read `.mcp.json` from the repo root and extract the `eodhd`, `ms365`, and `mssql` server configs. Pass them as `mcp_servers` dict to `ClaudeAgentOptions`. Derive `allowed_tools` from the enabled tool sets.

**Rationale**: Re-using `.mcp.json` as the single source of truth avoids duplicating server command/args. Filtering to only the 3 domain-relevant servers keeps the agent's tool namespace focused and prevents accidental access to non-domain servers (playwright, atlassian, context7).

**Key**: When loading from `.mcp.json`, strip `disabled`, `disabledTools`, `autoApprove`, and `gallery` fields — the Agent SDK's `McpStdioServerConfig` accepts only `command`, `args`, and optionally `env`.

**Alternatives considered**: Hard-code MCP server definitions in Python (rejected — creates dual-maintenance burden with `.mcp.json`); load all servers from `.mcp.json` (rejected — widened tool surface, slower startup).

---

## Decision 6: `allowed_tools` explicit allowlist

**Decision**: Enumerate all permitted tools explicitly in `src/agents/mcp_config.py`.

**eodhd tools** (free plan, not in disabledTools):
`mcp__eodhd__get_stocks_from_search`, `mcp__eodhd__get_exchange_tickers`, `mcp__eodhd__get_exchanges_list`, `mcp__eodhd__get_exchange_details`, `mcp__eodhd__get_symbol_change_history`, `mcp__eodhd__get_historical_stock_prices`, `mcp__eodhd__get_live_price_data`, `mcp__eodhd__get_us_live_extended_quotes`, `mcp__eodhd__get_company_news`, `mcp__eodhd__get_sentiment_data`, `mcp__eodhd__get_news_word_weights`, `mcp__eodhd__get_user_details`, `mcp__eodhd__retrieve_description_by_id`

**ms365 tools** (email read-only, not in disabledTools):
`mcp__ms365__list-accounts`, `mcp__ms365__login`, `mcp__ms365__logout`, `mcp__ms365__select-account`, `mcp__ms365__verify-login`, `mcp__ms365__get-current-user`, `mcp__ms365__list-users`, `mcp__ms365__list-mail-messages`, `mcp__ms365__get-mail-message`, `mcp__ms365__list-mail-folders`, `mcp__ms365__list-mail-child-folders`, `mcp__ms365__list-mail-folder-messages`, `mcp__ms365__search-query`

**mssql tools** (read-only, not in disabledTools):
`mcp__mssql__describe_table`, `mcp__mssql__list_tables`, `mcp__mssql__list_insights`, `mcp__mssql__export_query`, `mcp__mssql__read_query`

**Rationale**: Constitution Principle V prohibits wildcard tool grants. All listed tools are read-only, matching FR-007/FR-008 constraints.

---

## Decision 7: `company_data` skill — injected into agent system prompt

**Decision**: At `on_chat_start`, load `src/prompts/system_prompt.txt` (base prompt) and the content of `.claude/skills/company_data/SKILL.md`. Concatenate them as the agent's `system_prompt` in `ClaudeAgentOptions`.

**Rationale**: The `company_data` skill is a plain-text Markdown guide (EODHD tool usage, ticker conventions, free plan limits, IR page workflow). Injecting it into the system prompt provides the agent with the necessary context to use EODHD tools correctly without any additional MCP configuration.

**Note**: The skill file is ~185 lines. Combined with the base system prompt it remains well under the 8 000-token static context limit from Constitution Principle IV.

**Alternatives considered**: Skill as a separate MCP tool (rejected — unnecessary complexity; it's a static text guide); separate system prompt file containing merged content (rejected — creates dual-maintenance with the skill file).

---

## Decision 8: Model — `claude-sonnet-4-6`

**Decision**: Use `claude-sonnet-4-6` for the chatbot agent.

**Rationale**: Matches the Lead Agent model in `app-features.md`. Appropriate for interactive orchestration with tool calls. Haiku is too weak for multi-tool reasoning; Opus is over-specified for an interactive chatbot.

---

## Decision 9: Timeout handling

**Decision**: Wrap `query()` iteration in `asyncio.timeout(60)`. On `TimeoutError`, send `ERROR_TIMEOUT` message and clear `sdk_session_id` to force a fresh session on the next turn (the timed-out session state is undefined).

**Rationale**: Matches FR-009 (60-second hard timeout). Clearing session_id on timeout avoids resuming a corrupted/partial session.

---

## Unresolved / Deferred

None. All clarifications are resolved.
