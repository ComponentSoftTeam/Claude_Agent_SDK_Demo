# Implementation Plan: Basic Chatbot Foundation

**Branch**: `erno` | **Date**: 2026-03-07 | **Spec**: [spec.md](./spec.md)
**Input**: Feature specification from `specs/002-chatbot-foundation/spec.md`

## Summary

Build a web-based AI chat interface that streams Claude responses token-by-token, maintains multi-turn conversation context within a browser session, and handles all error paths with user-friendly feedback. This is the extensible foundation on which all future deep-research features will be layered.

The implementation uses Chainlit as the web UI (one `@cl.on_message` handler), the `anthropic` Python SDK for token-level streaming, and Pydantic v2 models for structured output validation. No persistence; all state lives in `cl.user_session`. The Agent SDK (`claude-agent-sdk`) is scaffolded but not yet exercised — it becomes active when tool-using agents are introduced in Feature 003+.

## Technical Context

**Language/Version**: Python 3.12
**Primary Dependencies**: Chainlit 2.x, anthropic (Python SDK), pydantic v2, uv
**Storage**: N/A — session-scoped in-memory only; no database or file persistence
**Testing**: pytest + pytest-asyncio + pytest-claude-agent-sdk
**Target Platform**: Desktop browser (Chrome/Firefox/Edge); Linux server backend
**Project Type**: web-service / chat application
**Performance Goals**: UI loads in < 5 s (SC-001); first streaming token in < 15 s for 95% of messages (SC-002); hard timeout at 30 s (clarification Q2)
**Constraints**: Streaming required (FR-006); no persistence across sessions (clarification Q3); single user per session; character counter warning at 4 000 chars (FR-011)
**Scale/Scope**: Internal / developer use; no concurrent-user target for v1

## Constitution Check

*GATE: All principles evaluated before Phase 1 design. Re-evaluated after.*

### Principle I — Code Quality

| Gate | Status | Notes |
|---|---|---|
| `ruff check .` must pass | ✅ Required | Enforced in Commit Gate |
| `black --check .` must pass | ✅ Required | Enforced in Commit Gate |
| No Pydantic validation errors on critical path | ✅ Required | `ChatResponse` and `MessageTurn` validated on every turn |
| No unresolved TODO/FIXME at merge | ✅ Required | Checked in PR review |
| Every business-logic module has a unit test | ✅ Required | `src/models/`, `src/prompts/` — all covered |

### Principle II — Testing Standards

| Gate | Status | Notes |
|---|---|---|
| TDD mandatory (red before green) | ✅ Required | Tests written first for all modules |
| Unit tests in `tests/unit/` | ✅ Required | `test_002_chatbot_foundation.py` covers models, prompt loading, validation, error handling |
| Integration tests in `tests/integration/` | ✅ Required | `test_002_chatbot_foundation.py` covers full conversation flow with LLM |
| LLM-as-judge for quality assertions | ✅ Required | Multi-turn context retention (SC-003) asserted via `claude_judge_client` |
| Test file naming: `test_NNN_feature_name.py` | ✅ Required | `test_002_chatbot_foundation.py` |

### Principle III — UX Consistency

| Gate | Status | Notes |
|---|---|---|
| All agent output structured (Pydantic) | ✅ Required | `ChatResponse` model wraps every completed turn |
| Error messages include originating agent name | ✅ Required | Format: `"[chatbot] <message>. Please try again."` |
| Prompt templates in `src/prompts/` | ✅ Required | `src/prompts/system_prompt.txt` |
| No inline f-string prompts > 3 lines | ✅ Required | System prompt loaded from file |

### Principle IV — Performance

| Gate | Status | Notes |
|---|---|---|
| No serial subagent calls where parallel is possible | ✅ N/A | Single agent; no subagents in this feature |
| Least-capable model for the task | ✅ Compliant | `claude-sonnet-4-6` for conversational chat (moderate reasoning, cost-balanced) |
| Performance goals in Technical Context | ✅ Present | Load < 5 s, first token < 15 s, timeout 30 s |
| Integration tests with latency assertions marked `@pytest.mark.performance` | ✅ Required | Load-time test marked accordingly |

### Principle V — Simplicity & Safety

| Gate | Status | Notes |
|---|---|---|
| Explicit minimal tool allowlist | ✅ Compliant | No tools granted to the chatbot agent (empty allowlist) |
| No wildcard tool grants | ✅ Compliant | N/A for this feature |
| No `bypassPermissions` | ✅ Compliant | Not used |
| No ad-hoc hooks | ✅ Compliant | No `PreToolUse`/`PostToolUse` hooks |
| No Agent Factory complexity | ✅ Compliant | Single, static agent configuration |

**Constitution Check result: PASS — no violations. Complexity Tracking not required.**

## Project Structure

### Documentation (this feature)

```text
specs/002-chatbot-foundation/
├── plan.md              # This file
├── research.md          # Phase 0 output
├── data-model.md        # Phase 1 output
├── quickstart.md        # Phase 1 output
├── contracts/
│   └── chat-session.md  # Phase 1 output
└── tasks.md             # Phase 2 output (/speckit.tasks command)
```

### Source Code (repository root)

```text
src/
├── app.py                     # Chainlit entry point — @cl.on_chat_start, @cl.on_message
├── models/
│   └── chat.py                # ChatResponse, MessageTurn Pydantic v2 models
└── prompts/
    └── system_prompt.txt      # Static system prompt loaded at startup

tests/
├── unit/
│   └── test_002_chatbot_foundation.py   # Models, prompt loading, validation, error handling
└── integration/
    ├── test_002_chatbot_foundation.py   # Async mocked tests: multi-turn context, error handling (no server required)
    └── test_002_e2e.py                  # Playwright E2E browser tests: UI load, streaming (requires running server on port 8000)
```

**Structure Decision**: Single-project layout (Option 1 from template). Chainlit handles the frontend natively — no separate frontend directory. The `src/` root maps directly to the Chainlit app. Future specs will extend `src/agents/` and `src/prompts/` without restructuring.

## Design Notes

### Streaming Architecture

Chainlit's `@cl.on_message` handler is `async`. Within it:
1. Validate input (empty check → FR-009; length check → FR-011).
2. Retrieve `history` from `cl.user_session`.
3. Append the new user `MessageTurn`.
4. Create a `cl.Message(content="")` for streaming.
5. Wrap the `AsyncAnthropic.messages.stream()` call in `asyncio.wait_for(timeout=30)`.
6. For each text delta, call `await response_msg.stream_token(token)`.
7. On success: validate `ChatResponse`, append assistant `MessageTurn`, call `await response_msg.update()`.
8. On timeout / error: display error message via `cl.Message(...).send()`, re-enable input.

See [research.md](./research.md) for full rationale and code pattern.

### Model Assignment

| Component | Model | Rationale |
|---|---|---|
| Chatbot agent | `claude-sonnet-4-6` | Conversational chat; moderate reasoning; cost-balanced for interactive use |

### Error Handling Matrix

| Trigger | Handler | User-visible message |
|---|---|---|
| Empty message | Pre-submit validation | Ignored (input re-enabled, no message sent) |
| `asyncio.TimeoutError` | `except asyncio.TimeoutError` | `"[chatbot] The request timed out after 30 seconds. Please try again."` |
| `anthropic.APIStatusError` | `except anthropic.APIStatusError` | `"[chatbot] The AI service is currently unavailable. Please try again."` |
| `anthropic.APIConnectionError` | `except anthropic.APIConnectionError` | `"[chatbot] The AI service is currently unavailable. Please try again."` |
| Empty / malformed response | Post-stream `ChatResponse` validation | `"[chatbot] An unexpected response was received. Please try again."` |
| Any other exception | Generic `except Exception` | `"[chatbot] Something went wrong. Please try again."` |

### Prompt Template

`src/prompts/system_prompt.txt` contains the static system prompt that defines the assistant's behaviour. It is loaded once at app startup via `@cl.on_chat_start` or at module import, and passed as the `system` parameter to every API call.

## Complexity Tracking

*No violations — table not required.*
