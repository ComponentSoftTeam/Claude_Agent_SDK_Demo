# Contract: Agent Streaming Event Rendering

**Feature**: `003-agent-sdk-mcp` | **Date**: 2026-03-07

This contract defines the mapping from Agent SDK message/event types to Chainlit UI elements, as required by FR-004 and User Story 2.

---

## Event Type → UI Element Mapping

| # | FR-004 Event Type | SDK Trigger | Chainlit Element | Properties |
|---|---|---|---|---|
| 1 | Thinking / reasoning indicator | `on_message` handler entry (before first SDK event) | `cl.Step` | `name="Thinking…"`, `type="llm"`, shown until first content block |
| 2 | Tool-call | `StreamEvent` `content_block_start` where `content_block.type == "tool_use"` | `cl.Step` | `name=tool_name`, `type="tool"`, streaming input JSON as content |
| 3 | Tool-result | `ToolResultMessage` received | `cl.Step` | `name=f"{tool_name} result"`, `type="tool"`, plain-language summary of result |
| 4 | Final answer text | `StreamEvent` `content_block_delta` where `delta.type == "text_delta"` | `cl.Message` | Streamed token-by-token via `stream_token()` |

---

## Event Ordering Guarantee

Events MUST appear in the following sequence per agent turn:

```
Thinking step (open → close)
  [zero or more times]:
    Tool-call step (open → stream inputs → close)
    Tool-result step (open → content → close)
Final answer message (stream → update)
```

A turn with no tool calls omits steps 2 and 3.

---

## Error Event Contract

| Condition | UI Element | Content |
|---|---|---|
| `asyncio.TimeoutError` | `cl.Message` | `"[chatbot] The request timed out after 60 seconds. Please try again."` |
| `anthropic.APIStatusError` / `APIConnectionError` | `cl.Message` | `"[chatbot] The AI service is currently unavailable. Please try again."` |
| Tool step returns error content | `cl.Step` (error status) | `"[chatbot] {tool_name} returned an error — proceeding with available data."` |
| Empty final answer | `cl.Message` | `"[chatbot] An unexpected response was received. Please try again."` |
| Generic exception | `cl.Message` | `"[chatbot] Something went wrong. Please try again."` |

All error messages MUST include the `[chatbot]` prefix per Constitution Principle III.

---

## Thinking Step Lifecycle

Since extended thinking is disabled (streaming compatibility), the "Thinking…" step is a UX progress indicator, not a token stream:

- **Open**: At the start of `on_message`, before calling `query()`
- **Close**: When the first `StreamEvent` `content_block_start` is received (tool_use OR text)
- **If no events arrive within 3 seconds**: Step remains open (SC-005 satisfied — the step itself is the visible indicator)

---

## Tool Step Content Format

Tool-call step content (streamed as `input_json_delta` arrives):
```
Tool: {tool_name}
Inputs: {accumulated_input_json}
```

Tool-result step content:
```
{plain-language summary of ToolResultMessage content, max 500 chars}
```
If the result exceeds 500 characters, show the first 500 characters followed by `… [truncated]`.
