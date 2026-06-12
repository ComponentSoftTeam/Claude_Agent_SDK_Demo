# src/ — Claude Agent SDK Implementation

The production implementation of the Customer Deep Research chatbot, built on the **Claude Agent SDK** with a **Chainlit** web UI.

## Tech Stack

- **Language:** Python 3.12
- **Agent framework:** `claude-agent-sdk` (ClaudeSDKClient — persistent subprocess per session)
- **Web UI:** Chainlit 2.10+
- **LLM:** Claude Haiku 4.5 (`claude-haiku-4-5`)
- **Auth:** Azure Entra ID (optional, via Chainlit built-in OAuth)
- **Data validation:** Pydantic v2
- **Package manager:** uv

## Project Structure

```text
src/
├── app.py                  # Main Chainlit app (streaming, tool display, file detection)
├── agents/
│   └── mcp_config.py       # MCP server config & ALLOWED_TOOLS allowlist
├── auth/
│   └── config.py           # Azure Entra ID OAuth validation
├── models/
│   └── chat.py             # Pydantic data models (AgentSession)
└── prompts/
    └── system_prompt.txt   # System prompt (skill instructions loaded separately)
```

## Architecture

Uses `ClaudeSDKClient` for a **persistent subprocess per browser session**. The `claude` subprocess and MCP servers start once in `on_chat_start` and stay alive until `on_chat_end` (tab close). Each user message calls `client.query(prompt)` + `client.receive_response()` on the existing subprocess.

**Session lifecycle:**
- `on_chat_start`: create `ClaudeSDKClient(options)`, `await client.connect()`, store in `cl.user_session`
- `on_message`: `await client.query(prompt)`, iterate `client.receive_response()`
- `on_chat_end`: `await client.disconnect()`

**Streaming model:** `StreamEvent` only fires for the FINAL assistant turn. Intermediate tool calls/results come as `AssistantMessage`/`UserMessage` pairs. Session continuity uses `resume=` with `sdk_session_id` from `ResultMessage`.

## Key Message Types

| Message type | What it carries | Action |
|---|---|---|
| `SystemMessage` | System prompt | Ignore |
| `AssistantMessage` | `ToolUseBlock` (id + name), `ThinkingBlock` | Parse tool calls, create "call" steps |
| `UserMessage` (actual data) | `ToolResultBlock` with data | Create "result" step |
| `StreamEvent` | Final response deltas | Stream to UI |
| `ResultMessage` | Cost/usage info + session ID | Finalize UI |

## Tool Access

Tools are controlled by `ALLOWED_TOOLS` in `agents/mcp_config.py`. Both MCP tools and built-in Claude Code CLI tools must be listed. Current allowlist: `WebSearch`, `WebFetch`, `Read`, `Grep`, `Glob`, `Bash`, `Write`, `Agent`.

Data sources are accessed via shell scripts (not MCP):
- `eodhd_data.py` — financial market data
- `ms365_mail.py` — email search (Microsoft Graph API)
- `mssql_data.py` — order/pack event history

## Skills

Loaded from `.claude/skills/`: `company_info`, `country_info`, `pdf`, `pptx`, `docx`, `xlsx`.

## File Export

After agent responses, `app.py` scans tool results for `.pdf`, `.pptx`, `.docx`, `.xlsx` files and serves them as download links. Exports are generated **sequentially** (never in parallel). Dependencies: `weasyprint`, `markdown` (Python); `pandoc` (apt); `pptxgenjs`, `docx` (Node.js global).

## Commands

```bash
# Local dev
unset CLAUDECODE && export CHAINLIT_URL=http://localhost:8000 && uv run chainlit run src/app.py --host 0.0.0.0 --port 8000

# Lint
ruff check .

# Tests
pytest
```

## Deployment

Azure Container Apps. See root CLAUDE.md for registry/update commands.

## Gotchas

- **`@` in Chainlit Step output** is eaten as a mention tag. Fix: wrap output in code fences.
- **Must unset `CLAUDECODE`** env var for local dev — Agent SDK subprocess fails inside another Claude Code session.
- **WebSocket keepalive** at 120s interval to survive Azure's 4-minute idle timeout.
- **KQL email syntax**: Use bare domain (`from:nokia.com`), not `from:@nokia.com`.
