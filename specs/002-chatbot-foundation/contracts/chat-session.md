# Interface Contract: Chat Session

**Feature**: 002-chatbot-foundation
**Date**: 2026-03-07

This document defines the behavioural contract of the Chainlit chat application — what it accepts, what it produces, and the guarantees it makes. This contract is the basis for acceptance tests.

---

## Input Contract

### User Message

| Attribute | Constraint |
|---|---|
| Type | Plain text string submitted via chat input field |
| Empty / whitespace-only | Rejected — not submitted to AI; no response generated |
| Length < 4 000 chars | Accepted without warning |
| Length ≥ 4 000 chars | Accepted with inline informational note prepended to AI response |
| Encoding | UTF-8 |

---

## Output Contract

### Success Response (streaming)

The application MUST begin emitting tokens within 30 seconds of message submission.

| Attribute | Guarantee |
|---|---|
| Delivery | Token-by-token streaming; first token appears before full response is ready |
| Content | Non-empty string; coherent natural language |
| Role | Always `"assistant"` |
| Context | References prior turns in the same session |
| Finalisation | `msg.update()` called after all tokens emitted |

### Error Response

Triggered when: service unavailable, request fails, timeout (30 s), or empty/malformed AI response.

| Attribute | Guarantee |
|---|---|
| Format | `"[chatbot] <human-readable description>. Please try again."` |
| Input field state | Re-enabled after error message is shown |
| History | Failed turn is NOT appended to session history |

### Empty Message (validation rejection)

| Attribute | Guarantee |
|---|---|
| Response | No AI call made; no response message sent |
| Input field state | Remains enabled; user can type a new message |

---

## Session Contract

| Behaviour | Guarantee |
|---|---|
| Isolation | Each browser tab has a fully isolated session |
| Context retention | All prior turns in the current session are sent with each request |
| Persistence | None — session history is discarded on browser refresh or tab close |
| Concurrency | Multiple tabs can coexist; they do not share history |

---

## Error Message Templates

| Scenario | Message |
|---|---|
| Service unavailable | `"[chatbot] The AI service is currently unavailable. Please try again."` |
| Timeout (30 s) | `"[chatbot] The request timed out after 30 seconds. Please try again."` |
| Empty / malformed response | `"[chatbot] An unexpected response was received. Please try again."` |
| Generic failure | `"[chatbot] Something went wrong. Please try again."` |
