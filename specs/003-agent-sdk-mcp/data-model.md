# Data Model: Agent-Powered Chatbot with Tool Access

**Feature**: `003-agent-sdk-mcp` | **Date**: 2026-03-07

---

## Entities

### 1. `AgentSession` (new — replaces manual `history` list)

Stored in `cl.user_session` per Chainlit tab.

| Field | Type | Constraints | Notes |
|---|---|---|---|
| `system_prompt` | `str` | Non-empty | Loaded once at `on_chat_start`; base prompt + company_data skill |
| `sdk_session_id` | `str \| None` | None = first turn | Agent SDK session ID; used for `resume=` on subsequent turns |

**Lifecycle**:
- Created in `on_chat_start`; `sdk_session_id=None`
- `sdk_session_id` set after first `query()` completes (captured from `ResultMessage.session_id`)
- Cleared (reset to `None`) on timeout or service error (to prevent resuming broken sessions)
- Isolated per Chainlit tab (Chainlit session isolation guarantees no cross-tab leakage)

**Pydantic model** (`src/models/chat.py`):
```python
class AgentSession(BaseModel):
    system_prompt: str
    sdk_session_id: str | None = None

    @field_validator("system_prompt")
    @classmethod
    def prompt_must_not_be_blank(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("system_prompt must not be empty")
        return v
```

---

### 2. `MessageTurn` (existing — retained for input validation only)

Unchanged from feature 002. Used only to validate and record the user's incoming turn index. The agent's response content is no longer stored manually; conversation history is managed by the Agent SDK session.

| Field | Type | Constraints |
|---|---|---|
| `role` | `Literal["user", "assistant"]` | Required |
| `content` | `str` | Non-empty, stripped |
| `turn_index` | `int` | ≥ 0 |

---

### 3. `ChatResponse` (existing — retained for structured output validation)

Unchanged from feature 002. Used to validate the collected final answer text before it is stored and presented.

| Field | Type | Constraints |
|---|---|---|
| `content` | `str` | Non-empty, stripped |
| `role` | `Literal["assistant"]` | Fixed |
| `turn_index` | `int` | ≥ 0 |
| `is_truncated` | `bool` | Default `False` |

---

### 4. `McpServerEntry` (new — internal, not a Pydantic model)

A typed dict used internally in `src/agents/mcp_config.py` to hold a filtered MCP server definition ready for passing to `ClaudeAgentOptions`.

| Field | Type | Notes |
|---|---|---|
| `command` | `str` | Shell command (e.g., `"python3"`, `"node"`, `"bash"`) |
| `args` | `list[str]` | Command arguments |
| `env` | `dict[str, str] \| None` | Optional environment variables |

This maps to `claude_agent_sdk.types.McpStdioServerConfig`.

---

## State Transitions

### AgentSession lifecycle

```
[on_chat_start]
     │
     ▼
AgentSession(sdk_session_id=None)
     │
     │ user sends message
     ▼
query(prompt=..., options=ClaudeAgentOptions(system_prompt=..., mcp_servers=..., allowed_tools=...))
     │
     │ on ResultMessage → capture session_id
     ▼
AgentSession(sdk_session_id="session-abc123")
     │
     │ user sends follow-up message
     ▼
query(prompt=..., options=ClaudeAgentOptions(..., resume="session-abc123"))
     │
     │ on timeout or service error
     ▼
AgentSession(sdk_session_id=None)   ← reset; next turn starts fresh
```

---

## Module Layout for Data Layer

```
src/
├── models/
│   └── chat.py          # MessageTurn, ChatResponse (unchanged) + AgentSession (new)
└── agents/
    ├── __init__.py
    └── mcp_config.py    # MCP server defs (loaded from .mcp.json) + ALLOWED_TOOLS list
```

---

## Validation Rules (summary)

| Rule | Enforced in |
|---|---|
| User input must not be blank/whitespace | `validate_message()` in `app.py` |
| `system_prompt` must not be blank | `AgentSession.prompt_must_not_be_blank` |
| Final answer must not be blank | `ChatResponse.content_must_not_be_blank` |
| `sdk_session_id` cleared on error/timeout | `on_message` error handlers |
| Only read-only MCP tools in `ALLOWED_TOOLS` | `mcp_config.py` explicit list |
