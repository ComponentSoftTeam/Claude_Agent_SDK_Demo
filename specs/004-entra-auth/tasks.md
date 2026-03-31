# Tasks: Microsoft Entra Authentication

**Input**: Design documents from `specs/004-entra-auth/`
**Prerequisites**: plan.md, spec.md, research.md, data-model.md, contracts/

**Tests**: Included per constitution (Principle II: TDD mandatory, Layer 1 unit + Layer 3 E2E GUI).

**Organization**: Tasks grouped by user story. US1 and US2 are both P1 but US2 depends on US1 (can't test endpoint protection without the auth gate). US3 (sign-out) is P2.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependencies)
- **[Story]**: Which user story (US1, US2, US3)
- Exact file paths included

---

## Phase 1: Setup

**Purpose**: Create auth module structure and install dependencies

- [x] T001 Create `src/auth/__init__.py` and `src/auth/config.py` module skeleton
- [x] T002 [P] Create `tests/unit/test_004_entra_auth.py` test file skeleton
- [x] T003 Verify `python-dotenv` is available (already a Chainlit dependency — confirm in `pyproject.toml`)

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Env var validation and mapping — MUST complete before any user story

**⚠️ CRITICAL**: Auth config is shared infrastructure for all user stories

### Tests for Foundation ⚠️

> **Write tests FIRST, confirm they FAIL before implementation**

- [x] T004 Unit test: `test_auth_config_valid_env` — given all three `AUTH_MICROSOFT_ENTRA_ID_*` env vars set, `validate_auth_env()` returns an `AuthConfig` with correct values — in `tests/unit/test_004_entra_auth.py`
- [x] T005 Unit test: `test_auth_config_missing_tenant_id` — given `AUTH_MICROSOFT_ENTRA_ID_TENANT_ID` unset, `validate_auth_env()` raises `SystemExit` with message naming the missing var — in `tests/unit/test_004_entra_auth.py`
- [x] T006 Unit test: `test_auth_config_missing_client_id` — given `AUTH_MICROSOFT_ENTRA_ID_ID` unset, raises `SystemExit` naming the var — in `tests/unit/test_004_entra_auth.py`
- [x] T007 Unit test: `test_auth_config_missing_client_secret` — given `AUTH_MICROSOFT_ENTRA_ID_SECRET` unset, raises `SystemExit` naming the var — in `tests/unit/test_004_entra_auth.py`
- [x] T008 Unit test: `test_auth_config_whitespace_only` — given any var set to whitespace-only string, raises `SystemExit` — in `tests/unit/test_004_entra_auth.py`
- [x] T009 Unit test: `test_auth_config_multiple_missing` — given two vars unset, error message names both missing vars — in `tests/unit/test_004_entra_auth.py`
- [x] T010 Unit test: `test_set_oauth_env_vars` — given valid `AuthConfig`, `set_oauth_env_vars()` sets `OAUTH_AZURE_AD_CLIENT_ID`, `OAUTH_AZURE_AD_CLIENT_SECRET`, `OAUTH_AZURE_AD_TENANT_ID`, and `OAUTH_AZURE_AD_ENABLE_SINGLE_TENANT=true` in `os.environ` — in `tests/unit/test_004_entra_auth.py`

### Implementation for Foundation

- [x] T011 Implement `AuthConfig` Pydantic model in `src/auth/config.py` — fields: `tenant_id`, `client_id`, `client_secret` (all `str`)
- [x] T012 Implement `validate_auth_env()` in `src/auth/config.py` — reads `AUTH_MICROSOFT_ENTRA_ID_*` from `os.environ`, validates non-empty/non-whitespace, returns `AuthConfig` or exits with error listing missing var names
- [x] T013 Implement `set_oauth_env_vars(config: AuthConfig)` in `src/auth/config.py` — maps to `OAUTH_AZURE_AD_*` env vars and sets `OAUTH_AZURE_AD_ENABLE_SINGLE_TENANT=true`
- [x] T014 Export `validate_auth_env` and `set_oauth_env_vars` from `src/auth/__init__.py`
- [x] T015 Run `pytest tests/unit/test_004_entra_auth.py` — all T004–T010 tests MUST pass
- [x] T016 Run `ruff check .` and `black --check .` — zero errors

**Checkpoint**: Auth configuration module complete. Env var validation and mapping ready.

---

## Phase 3: User Story 1 — Authenticated Access to Chatbot (Priority: P1) 🎯 MVP

**Goal**: Unauthenticated users are redirected to Microsoft Entra sign-in; after authentication they access the chatbot.

**Independent Test**: Navigate to app URL unauthenticated → redirected to Entra sign-in → sign in → chatbot accessible → page refresh preserves session.

### Tests for User Story 1 ⚠️

> **Write tests FIRST, confirm they FAIL before implementation**

- [x] T017 [P] [US1] Unit test: `test_oauth_callback_azure_ad_returns_user` — given `provider_id="azure-ad"`, `oauth_callback()` returns `default_user` — in `tests/unit/test_004_entra_auth.py`
- [x] T018 [P] [US1] Unit test: `test_oauth_callback_unknown_provider_returns_none` — given `provider_id="github"`, `oauth_callback()` returns `None` — in `tests/unit/test_004_entra_auth.py`

### Implementation for User Story 1

- [x] T019 [US1] Add auth initialization to `src/app.py` — at module level (before Chainlit starts), call `validate_auth_env()` and `set_oauth_env_vars()` from `src/auth`
- [x] T020 [US1] Add `@cl.oauth_callback` handler in `src/app.py` — accept all `azure-ad` users by returning `default_user`; return `None` for other providers
- [x] T021 [US1] Run `pytest tests/unit/test_004_entra_auth.py` — T017–T018 MUST pass
- [x] T022 [US1] Run `ruff check .` and `black --check .` — zero errors

### E2E GUI Test for User Story 1 (Layer 3)

- [x] T023 [US1] E2E test: start the app with valid `AUTH_MICROSOFT_ENTRA_ID_*` env vars (`uv run chainlit run src/app.py &`), navigate to `http://localhost:8000` via Playwright MCP, verify the page redirects to Microsoft Entra sign-in (URL contains `login.microsoftonline.com`) — take screenshot for evidence

**Checkpoint**: Auth gate active. Unauthenticated users redirected to Entra. After sign-in, chatbot is accessible.

---

## Phase 4: User Story 2 — Rejected Access for Unauthenticated Requests (Priority: P1)

**Goal**: All chatbot endpoints (pages, WebSocket) reject or redirect unauthenticated access.

**Independent Test**: Send HTTP requests to chatbot endpoints without auth → receive redirect or 401.

**Note**: This story is inherently satisfied by Chainlit's OAuth middleware once US1 is implemented. This phase validates it explicitly.

### E2E GUI Test for User Story 2 (Layer 3)

- [x] T024 [US2] E2E test: with the app running (from T023), use Playwright MCP to attempt navigating to `http://localhost:8000` without signing in — verify redirect to Entra sign-in page. Attempt a direct fetch to a chatbot API endpoint — verify HTTP 401 or redirect. Take screenshot.

**Checkpoint**: All endpoints protected. No chatbot functionality exposed to unauthenticated users.

---

## Phase 5: User Story 3 — Sign Out (Priority: P2)

**Goal**: Authenticated users can sign out, clearing their local Chainlit session.

**Independent Test**: Sign in → click logout → verify redirect to sign-in page → navigating back requires re-authentication.

**Note**: Chainlit provides a built-in logout button when OAuth is active. No custom implementation needed — this phase validates the behavior.

### E2E GUI Test for User Story 3 (Layer 3)

- [x] T025 [US3] E2E test: with an authenticated session, locate the logout/sign-out button in the Chainlit UI via Playwright MCP `browser_snapshot`, click it, verify the user is redirected to the sign-in page. Navigate back to `http://localhost:8000` and verify re-authentication is required. Take screenshot.

**Checkpoint**: Sign-out works. Local session cleared. Re-authentication required after logout.

---

## Phase 6: Polish & Cross-Cutting Concerns

**Purpose**: Entra app registration, documentation, final validation

- [x] T026 Create "CustomerDeepResearchDemo" app registration in Microsoft Entra admin center per `specs/004-entra-auth/quickstart.md` — set redirect URI to `http://localhost:8000/auth/oauth/azure-ad/callback`, request `User.Read` delegated permission, copy client ID and secret
- [x] T027 Update `.env` with new `AUTH_MICROSOFT_ENTRA_ID_ID` and `AUTH_MICROSOFT_ENTRA_ID_SECRET` values from the app registration (keep `AUTH_MICROSOFT_ENTRA_ID_TENANT_ID` unchanged)
- [x] T028 Run full test suite: `pytest tests/unit/test_004_entra_auth.py` — all unit tests pass
- [x] T029 Run `ruff check .` and `black --check .` — zero errors
- [x] T030 Manual end-to-end validation: start app, sign in with real Entra credentials, use chatbot, sign out, verify full flow per quickstart.md verification checklist. Also verify: SC-002 (redirect + callback feels instant, <2s), SC-003 (session persists across page refresh within 1 hour), FR-008 (auth outage shows Chainlit's default error page)

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (Phase 1)**: No dependencies — start immediately
- **Foundational (Phase 2)**: Depends on Phase 1 — BLOCKS all user stories
- **US1 (Phase 3)**: Depends on Phase 2
- **US2 (Phase 4)**: Depends on US1 (validates the auth gate US1 enables)
- **US3 (Phase 5)**: Depends on US1 (needs an authenticated session to test sign-out)
- **Polish (Phase 6)**: Depends on all user stories; T026–T027 (Entra registration) can run in parallel with Phases 1–5 for code that doesn't need real auth

### Within Each Phase

- Tests MUST be written and FAIL before implementation (TDD)
- Foundation: all T004–T010 tests are [P] (parallel), then T011–T014 implementation
- US1: T017–T018 tests (parallel), then T019–T020 implementation

### Parallel Opportunities

```text
Phase 2 tests (sequential — all in same file):
  T004, T005, T006, T007, T008, T009, T010

Phase 2 implementation:
  T011  → T012 (depends on AuthConfig model)
  T013 (parallel with T012, different function)
  T014 (depends on T012, T013)

Phase 3 tests (parallel):
  T017, T018

Phase 3 implementation:
  T019  → T020 (sequential, both modify src/app.py)
```

---

## Implementation Strategy

### MVP First (User Story 1 Only)

1. Complete Phase 1: Setup (T001–T003)
2. Complete Phase 2: Foundational (T004–T016)
3. Complete Phase 3: User Story 1 (T017–T023)
4. **STOP and VALIDATE**: App redirects to Entra, auth works
5. This is a deployable MVP — the app is protected

### Incremental Delivery

1. Setup + Foundational → Auth config validated
2. Add US1 → Auth gate active → **MVP deployed**
3. Add US2 → Endpoint protection verified explicitly
4. Add US3 → Sign-out validated
5. Polish → Entra registration, full validation

---

## Notes

- Total tasks: 30 (T001–T030)
- Per story: Setup=3, Foundation=13, US1=7, US2=1, US3=1, Polish=5
- US2 and US3 are lightweight because Chainlit's OAuth middleware handles the behavior — tasks are validation-focused
- T026–T027 (Entra app registration) require Azure portal access — can be done anytime before final E2E validation
- All unit tests in a single file (`tests/unit/test_004_entra_auth.py`) per convention `test_NNN_feature_name.py`
