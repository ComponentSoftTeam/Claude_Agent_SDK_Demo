# Quickstart: Agent-Powered Chatbot with Tool Access

**Feature**: `003-agent-sdk-mcp` | **Date**: 2026-03-07

---

## Prerequisites

1. Python 3.12 + `uv` installed
2. The following environment variables set (in `.env` or shell):

```bash
ANTHROPIC_API_KEY=...
EODHD_API_KEY=...
MS365_MCP_TENANT_ID=...
MS365_MCP_CLIENT_ID=...
MS365_MCP_CLIENT_SECRET=...
MS365_MCP_TARGET_USER=...
MSSQL_CONNECTION_STRING=...
```

3. Node.js (for ms365 MCP server: `node /home/erno/GIT/Claude_Agent_SDK/ms365/dist/index.js`)
4. Python 3 accessible at `python3` (for eodhd MCP server)

---

## Install Dependencies

```bash
uv sync
```

`claude-agent-sdk` is already declared in `pyproject.toml`.

---

## Run the Chatbot

```bash
uv run chainlit run src/app.py --host 0.0.0.0 --port 8000
```

Open `http://localhost:8000` in a browser.

---

## Verify Tool Access

Ask the chatbot:
- `"What is the current share price of Apple?"` — exercises eodhd tools
- `"Find emails from john@example.com"` — exercises ms365 tools
- `"What tables are in the orders database?"` — exercises mssql tools

Each response should show a "Thinking…" step, followed by tool-call and tool-result steps, then the final answer.

---

## Run Tests

```bash
# Unit tests (no LLM calls)
uv run pytest tests/unit/test_003_agent_sdk_mcp.py -v

# Integration tests (real Claude API calls — requires ANTHROPIC_API_KEY)
uv run pytest tests/integration/test_003_agent_sdk_mcp.py -v -m llm
```

---

## Key Files

| File | Purpose |
|---|---|
| `src/app.py` | Chainlit entry point — Agent SDK integration |
| `src/agents/mcp_config.py` | MCP server definitions + allowed tools list |
| `src/models/chat.py` | Pydantic models including `AgentSession` |
| `src/prompts/system_prompt.txt` | Base system prompt |
| `src/prompts/company_data_skill.txt` | Company data skill (injected into system prompt) |
| `.mcp.json` | MCP server command/args (source of truth for server config) |
| `specs/003-agent-sdk-mcp/contracts/agent-streaming-events.md` | Streaming event rendering contract |
