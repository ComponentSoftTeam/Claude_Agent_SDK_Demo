# Data Model: Microsoft Entra Authentication

**Feature**: 004-entra-auth | **Date**: 2026-03-09

## Entities

### AuthConfig

Configuration object validated at startup. Not persisted — loaded from environment.

| Field | Type | Source | Required |
|-------|------|--------|----------|
| tenant_id | str | `AUTH_MICROSOFT_ENTRA_ID_TENANT_ID` | Yes |
| client_id | str | `AUTH_MICROSOFT_ENTRA_ID_ID` | Yes |
| client_secret | str | `AUTH_MICROSOFT_ENTRA_ID_SECRET` | Yes |
| single_tenant | bool | Hardcoded `True` | Yes |

**Validation rules**:
- All three env vars must be non-empty strings
- No format validation on values (Entra will reject invalid credentials at auth time)

### AuthenticatedUser (Chainlit cl.User)

Chainlit's built-in `cl.User` object, populated by the OAuth callback. Not a custom model — uses Chainlit's default.

| Field | Type | Source |
|-------|------|--------|
| identifier | str | Entra user principal name (email) |
| metadata | dict | `raw_user_data` from Entra token (name, email, tenant) |

**Lifecycle**: Created on successful OAuth callback → stored in Chainlit session → destroyed on logout or session expiry.

### Session (Chainlit-managed)

No custom session model. Chainlit manages authenticated sessions internally via cookies/tokens.

| Aspect | Value |
|--------|-------|
| Session timeout (connection loss) | 3600s (existing config) |
| User session expiry | 1296000s / 15 days (existing config) |
| Storage | In-memory (Chainlit default) |

## State Transitions

```
Unauthenticated → [Navigate to app] → Redirect to Entra
Redirect to Entra → [Sign in] → OAuth Callback → Authenticated
Authenticated → [Logout] → Unauthenticated
Authenticated → [Session expiry] → Unauthenticated
Authenticated → [Page refresh] → Authenticated (session preserved)
```

## Relationships

- `AuthConfig` is a singleton loaded once at startup; consumed by Chainlit's OAuth middleware.
- `AuthenticatedUser` is 1:1 with a Chainlit session; the `cl.user_session` already used by the app gains a `.user` attribute automatically when OAuth is active.
- The existing `AgentSession` model in `src/models/chat.py` is unaffected — it continues to track the Agent SDK session ID within the authenticated Chainlit session.
