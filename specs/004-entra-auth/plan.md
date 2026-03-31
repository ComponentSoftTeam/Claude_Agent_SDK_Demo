# Implementation Plan: Microsoft Entra Authentication

**Branch**: `erno` (all work on single branch per constitution) | **Date**: 2026-03-09 | **Spec**: [spec.md](spec.md)
**Input**: Feature specification from `specs/004-entra-auth/spec.md`

## Summary

Add Microsoft Entra ID (Azure AD) authentication to the Chainlit chatbot so that only authenticated organizational users can access it. Chainlit natively supports Azure AD as an OAuth provider — the implementation requires environment variable mapping, a `@cl.oauth_callback` handler in `src/app.py`, an Entra app registration named "CustomerDeepResearchDemo", and startup validation of required configuration.

## Technical Context

**Language/Version**: Python 3.12
**Primary Dependencies**: Chainlit 2.10+ (built-in OAuth/Azure AD support), python-dotenv (env loading)
**Storage**: N/A (no persistent auth storage; Chainlit manages sessions in-memory)
**Testing**: pytest + pytest-asyncio (unit), Playwright MCP (E2E GUI)
**Target Platform**: Linux server (Docker container), local dev on WSL2
**Project Type**: Web application (Chainlit chat UI)
**Performance Goals**: Application-side sign-in flow (redirect + callback processing) completes in <2s (Entra's own page latency excluded); session persists ≥1 hour
**Constraints**: Single-tenant Entra only; no RBAC; all authenticated users authorized
**Scale/Scope**: Small team usage; no high-concurrency requirements for auth layer

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| Principle | Status | Notes |
|-----------|--------|-------|
| I. Code Quality | PASS | `ruff check .` and `black --check .` will be enforced; no new Pydantic validation on critical path beyond existing ChatResponse |
| II. Testing Standards | PASS | Layer 1: unit tests for env validation and oauth callback logic. Layer 3: E2E Playwright test for sign-in redirect. Layer 2 integration tests not applicable (no agent/LLM calls in auth). TDD will be followed. |
| III. UX Consistency | PASS | Error messages for auth failures follow existing `[chatbot]` prefix pattern. No new unstructured string output. |
| IV. Performance | PASS | No subagent calls involved; auth is a Chainlit middleware concern. Performance goals documented above. |
| V. Simplicity & Safety | PASS | No new tools, hooks, or complex abstractions. Uses Chainlit's built-in OAuth — minimal code addition. No `bypassPermissions`. |
| Branching | PASS | All work on `erno` branch. |
| Spec-First | PASS | Spec committed at `specs/004-entra-auth/spec.md`. |

No violations. Complexity Tracking table not needed.

## Project Structure

### Documentation (this feature)

```text
specs/004-entra-auth/
├── plan.md              # This file
├── research.md          # Phase 0: Chainlit OAuth + Entra research
├── data-model.md        # Phase 1: Auth entities (minimal)
├── quickstart.md        # Phase 1: Setup guide for Entra app registration
├── contracts/           # Phase 1: Auth endpoint contracts
└── tasks.md             # Phase 2 output (/speckit.tasks)
```

### Source Code (repository root)

```text
src/
├── app.py               # MODIFIED: add @cl.oauth_callback, startup env validation
├── auth/                # NEW: auth configuration module
│   ├── __init__.py
│   └── config.py        # Env var validation, OAUTH_AZURE_AD_* export
├── agents/
├── models/
│   └── chat.py          # EXISTING (no changes needed)
└── prompts/

tests/
├── unit/
│   └── test_004_entra_auth.py    # Unit tests: env validation, oauth callback
└── integration/

.env                     # MODIFIED: AUTH_MICROSOFT_ENTRA_ID_* vars updated with new app registration
.chainlit/config.toml    # EXISTING (no changes needed; OAuth enabled via env vars)
```

**Structure Decision**: Existing single-project structure. New `src/auth/` module for auth configuration (env var validation and mapping). Main changes in `src/app.py` to wire up the OAuth callback.

## Complexity Tracking

> No violations to justify.
