# Research: Basic Chatbot Foundation (002)

**Date**: 2026-03-07
**Spec**: [spec.md](./spec.md)

---

## Decision 1: Streaming Library for Token-by-Token Output

**Decision**: Use the `anthropic` Python SDK (`AsyncAnthropic`) directly for streaming within Chainlit's `on_message` handler.

**Rationale**: The `claude-agent-sdk` (`ClaudeSDKClient`) is designed for tool-using agents and exposes streaming at the `AssistantMessage` event level, not the individual token level. The `anthropic` SDK's `client.messages.stream()` yields individual text deltas, enabling true token-by-token streaming as required by FR-006. The `anthropic` package is a core transitive dependency of `claude-agent-sdk`, so using it directly is fully compatible with the mandated tech stack.

**Future path**: When tool-using subagents are introduced (Features 003+), `ClaudeSDKClient` / `query()` from `claude-agent-sdk` will be used for the orchestration layer. This chatbot foundation provides a clean entry point (`src/app.py`) that can be evolved into the Agent SDK pattern without a full rebuild (FR-010).

**Alternatives considered**:
- `ClaudeSDKClient.receive_response()` — Yields complete `AssistantMessage` objects; does not provide individual token deltas; unsuitable for FR-006.
- Polling-based non-streaming — Violates FR-006 explicitly; rejected.

---

## Decision 2: Conversation History Management

**Decision**: Store conversation history as a list of `{"role": str, "content": str}` dicts in `cl.user_session` per Chainlit session.

**Rationale**: Chainlit provides `cl.user_session` as a per-browser-tab isolated dictionary. Storing history there satisfies FR-005 (context preserved across turns) and FR-004 (full session history visible) while remaining session-scoped (no persistence — per clarification Q3). Each new browser session starts with an empty history list. This matches the confirmed assumption: refresh clears the conversation.

Chainlit also exposes `cl.chat_context.to_openai()` as a helper, but manual history management gives finer control (e.g., trimming, injecting system prompts) and avoids coupling to Chainlit internals for what is a simple list operation.

**Alternatives considered**:
- `cl.chat_context.to_openai()` — Convenient but less explicit; relies on Chainlit internal accumulation which may interfere with error-recovery flows. Rejected in favour of manual management.
- Persistent database (e.g., SQLite) — Explicitly out of scope per clarification Q3 and Assumptions section. Not considered.

---

## Decision 3: System Prompt Strategy

**Decision**: Store the system prompt as a plain text file at `src/prompts/system_prompt.txt`, loaded once at app start.

**Rationale**: Constitution Principle III mandates that prompt templates live in `src/prompts/` as plain text or Jinja2 files. The chatbot system prompt is static for this version (no dynamic variables needed) so plain text is sufficient. Loading once at startup avoids repeated I/O.

**Alternatives considered**:
- Inline f-string in `app.py` — Prohibited by Constitution Principle III for prompts longer than 3 lines.
- Jinja2 template — Appropriate for future versions with dynamic context injection; overkill for static prompt.

---

## Decision 4: Response Model

**Decision**: Define a `ChatResponse` Pydantic v2 model representing a completed assistant turn.

**Rationale**: Constitution Principle III requires all agent output to be structured (Pydantic model or defined JSON schema); unstructured string blobs must not be returned as final results. `ChatResponse` wraps the assembled text and metadata for the completed turn. During streaming, tokens are accumulated into the model after streaming completes.

Fields: `content: str`, `role: Literal["assistant"]`, `turn_index: int`.

---

## Decision 5: Error Handling Pattern

**Decision**: All error paths (service unavailable, timeout, empty/malformed response) display a consistent message:
`"[chatbot] <human-readable description>. Please try again."`

**Rationale**: Constitution Principle III requires error messages to include the originating subagent name and suggest a remediation step. For this single-agent chatbot, the originating name is `"chatbot"`. The timeout threshold (30s per clarification Q2) is enforced via `asyncio.wait_for()` wrapping the streaming call. Empty or malformed responses (clarification Q5) are caught by checking `content.strip() == ""` after streaming completes.

---

## Decision 6: Character Counter (FR-011)

**Decision**: Implement character counting via Chainlit's `@cl.on_message` handler — validate `len(message.content)` before sending, and use Chainlit's `cl.Message` with a warning prefix for messages approaching 4 000 characters.

**Rationale**: Chainlit does not expose a native client-side character counter widget. The soft-limit warning (clarification Q4) can be implemented server-side: when the message length exceeds 4 000 characters, prepend an inline informational note to the response acknowledging the long input. This is simpler than a custom JS widget and works within Chainlit's constraints.

**Alternatives considered**:
- Custom Chainlit element (JavaScript widget) — Requires frontend customization; significantly more complex for a warning-only (non-blocking) feature. Deferred to future enhancement.
- Hard block at 4 000 chars — Rejected per clarification Q4 (soft limit, not hard block).

---

## Key Library Patterns

### Chainlit Streaming Pattern

```python
@cl.on_chat_start
async def on_chat_start():
    cl.user_session.set("history", [])

@cl.on_message
async def on_message(message: cl.Message):
    history = cl.user_session.get("history")
    history.append({"role": "user", "content": message.content})

    response_msg = cl.Message(content="")
    async with client.messages.stream(..., messages=history) as stream:
        async for text in stream.text_stream:
            await response_msg.stream_token(text)

    history.append({"role": "assistant", "content": response_msg.content})
    cl.user_session.set("history", history)
    await response_msg.update()
```

### Timeout Enforcement

```python
import asyncio

try:
    async with asyncio.timeout(30):
        # streaming call
except asyncio.TimeoutError:
    await cl.Message(content="[chatbot] The request timed out. Please try again.").send()
```
