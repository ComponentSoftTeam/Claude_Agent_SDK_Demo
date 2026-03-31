# Research: Microsoft Entra Authentication for Chainlit

**Feature**: 004-entra-auth | **Date**: 2026-03-09

## R1: Chainlit Native OAuth Provider for Azure AD

**Decision**: Use Chainlit's built-in Azure AD OAuth provider.

**Rationale**: Chainlit 2.x natively supports Azure AD (Microsoft Entra) as one of its built-in OAuth providers. No third-party libraries or custom OAuth flows needed. The provider handles the full authorization code flow including token exchange and user info retrieval.

**Alternatives considered**:
- Custom OIDC middleware (e.g., `authlib`, `msal`): Rejected — unnecessary complexity when Chainlit provides native support.
- Reverse proxy auth (e.g., Azure App Service Easy Auth): Rejected — adds infrastructure dependency and bypasses Chainlit's session management.

## R2: Environment Variable Mapping

**Decision**: Map `AUTH_MICROSOFT_ENTRA_ID_*` env vars to Chainlit's expected `OAUTH_AZURE_AD_*` env vars at application startup.

**Rationale**: Chainlit expects specific env var names:
- `OAUTH_AZURE_AD_CLIENT_ID` ← from `AUTH_MICROSOFT_ENTRA_ID_ID`
- `OAUTH_AZURE_AD_CLIENT_SECRET` ← from `AUTH_MICROSOFT_ENTRA_ID_SECRET`
- `OAUTH_AZURE_AD_TENANT_ID` ← from `AUTH_MICROSOFT_ENTRA_ID_TENANT_ID`
- `OAUTH_AZURE_AD_ENABLE_SINGLE_TENANT=true` (hardcoded, since spec requires single-tenant)

The mapping is done in Python at startup (before Chainlit initializes) by reading the `.env` file and setting `os.environ` values. This avoids requiring users to maintain duplicate env vars.

**Alternatives considered**:
- Rename env vars in `.env` to match Chainlit's expected names: Rejected — the `AUTH_MICROSOFT_ENTRA_ID_*` naming convention is established in the project and a new app registration will use these names.
- Use a `.env.chainlit` file: Rejected — adds configuration fragmentation.

## R3: OAuth Callback Implementation

**Decision**: Implement `@cl.oauth_callback` in `src/app.py` that accepts all authenticated Azure AD users.

**Rationale**: Per spec FR-003, all users from the configured tenant are authorized. The callback simply returns `default_user` for `azure-ad` provider. No role checking or group filtering needed.

```python
@cl.oauth_callback
def oauth_callback(provider_id, token, raw_user_data, default_user):
    if provider_id == "azure-ad":
        return default_user
    return None
```

## R4: Entra App Registration Requirements

**Decision**: Create a new app registration named "CustomerDeepResearchDemo" in the Entra tenant.

**Rationale**: The existing `AUTH_MICROSOFT_ENTRA_ID_*` credentials belong to another application. A new registration is needed with:
- **Name**: CustomerDeepResearchDemo
- **Supported account types**: Single tenant (this org only)
- **Redirect URIs**:
  - Local dev: `http://localhost:8000/auth/oauth/azure-ad/callback`
  - Production: `https://<production-url>/auth/oauth/azure-ad/callback`
- **Client secret**: Generated and stored in `.env` as `AUTH_MICROSOFT_ENTRA_ID_SECRET`
- **API permissions**: `User.Read` (delegated) — for basic profile info (name, email)

## R5: Startup Validation

**Decision**: Validate all three `AUTH_MICROSOFT_ENTRA_ID_*` env vars at import time in `src/auth/config.py`, raising `SystemExit` with a clear message if any are missing.

**Rationale**: Per spec FR-008, the application must fail to start with a clear error. Validating at import time (before Chainlit starts serving) ensures fast feedback.

**Alternatives considered**:
- Validate lazily on first auth request: Rejected — delayed error discovery, confusing user experience.

## R6: Sign-Out Behavior

**Decision**: Use Chainlit's built-in logout button (appears automatically when OAuth is active). Local session only — no Entra-side single logout.

**Rationale**: Chainlit displays a logout button in the UI header when OAuth is enabled. Clicking it clears the Chainlit session. Full Entra SLO (calling the Azure AD `/logout` endpoint) is not natively supported by Chainlit and is not required by the spec (FR-006 says "clears the local session").

## R7: Session Persistence

**Decision**: Rely on Chainlit's existing session timeout configuration (`.chainlit/config.toml` already has `session_timeout = 3600` and `user_session_timeout = 1296000`).

**Rationale**: SC-003 requires sessions to persist ≥1 hour. The existing `session_timeout = 3600` (1 hour) handles connection loss recovery, and `user_session_timeout = 1296000` (15 days) handles user session expiry. No changes needed.
