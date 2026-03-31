# Data Model: Basic Chatbot Foundation (002)

**Date**: 2026-03-07
**Spec**: [spec.md](./spec.md)

---

## Entities

### ConversationSession

Represents the stateful context for a single user's browser session. Scoped entirely to the Chainlit session lifecycle — created when a user opens the app, destroyed on browser refresh or tab close.

| Field | Type | Rules |
|---|---|---|
| `session_id` | `str` | Assigned by Chainlit at session start; unique per browser tab |
| `history` | `list[MessageTurn]` | Ordered list of turns; empty at session start; append-only |
| `created_at` | `datetime` | UTC timestamp of session start |

**Lifecycle**: Created on `@cl.on_chat_start`. Destroyed on session end (refresh, tab close). Not persisted.

---

### MessageTurn

A single exchange unit — one user message and its corresponding assistant response. Used as the element type in `ConversationSession.history`.

| Field | Type | Rules |
|---|---|---|
| `role` | `Literal["user", "assistant"]` | Must be exactly one of these two values |
| `content` | `str` | Non-empty; trimmed of leading/trailing whitespace |
| `turn_index` | `int` | 0-based position in the conversation; monotonically increasing |

**Validation rules**:
- `content` MUST NOT be empty or whitespace-only (enforced before adding user turns; see FR-009)
- `role` alternates user → assistant → user → … (enforced by the message loop)
- `turn_index` is always `len(history)` at time of insertion

---

### ChatResponse

The structured output of a completed assistant turn. Produced after streaming completes; satisfies Constitution Principle III (no unstructured string blobs as final results).

| Field | Type | Rules |
|---|---|---|
| `content` | `str` | Non-empty; MUST NOT be blank (empty = error condition per clarification Q5) |
| `role` | `Literal["assistant"]` | Always `"assistant"` |
| `turn_index` | `int` | Matches the `MessageTurn` it represents |
| `is_truncated` | `bool` | `False` for this version; placeholder for future context-window truncation logic |

---

## State Transitions

### Session Lifecycle

```
[Browser opens URL]
        │
        ▼
   Session Created
   history = []
        │
        ├─── [User sends message]
        │           │
        │           ▼
        │     Validate message
        │     (empty? → reject)
        │     (>4000 chars? → warn, continue)
        │           │
        │           ▼
        │     Append user MessageTurn
        │     Call AI with full history
        │           │
        │           ├── [AI streams tokens] → stream to UI
        │           │
        │           ├── [Timeout 30s] → show error, re-enable input
        │           │
        │           ├── [Service error] → show error, re-enable input
        │           │
        │           └── [Empty/malformed response] → show error, re-enable input
        │                       │
        │                       ▼ (success path only)
        │               Append assistant MessageTurn
        │               history updated in session
        │
        └─── [Browser refresh / tab close]
                    │
                    ▼
             Session Destroyed
             history discarded
```

---

## Notes

- No database schema required — all state is in-memory within the Chainlit session.
- The `history` list sent to the AI API excludes the system prompt (system prompt is sent separately).
- Maximum history size for this version: unbounded (no trimming). Future specs may add context-window management.
