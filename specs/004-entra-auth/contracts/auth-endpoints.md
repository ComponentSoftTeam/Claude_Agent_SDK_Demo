# Auth Endpoint Contracts

**Feature**: 004-entra-auth | **Date**: 2026-03-09

These endpoints are managed by Chainlit's built-in OAuth middleware. They are not custom code but are documented here for completeness and testing reference.

## OAuth Flow Endpoints (Chainlit-managed)

### GET /auth/oauth/azure-ad

**Purpose**: Initiate OAuth authorization code flow with Microsoft Entra.

**Behavior**: Redirects the user's browser to Microsoft Entra's `/authorize` endpoint with:
- `client_id` from `OAUTH_AZURE_AD_CLIENT_ID`
- `redirect_uri` = `{CHAINLIT_URL}/auth/oauth/azure-ad/callback`
- `response_type` = `code`
- `scope` = `openid profile email User.Read`
- `prompt` = per `OAUTH_AZURE_AD_PROMPT` env var (default: none)

### GET /auth/oauth/azure-ad/callback

**Purpose**: Handle the authorization code callback from Microsoft Entra.

**Query Parameters**:
- `code` (string): Authorization code from Entra
- `state` (string): CSRF state token

**Behavior**:
1. Exchanges authorization code for access token with Entra's `/token` endpoint
2. Fetches user info from Microsoft Graph `/me`
3. Invokes `@cl.oauth_callback` with provider_id, token, raw_user_data, default_user
4. If callback returns a `cl.User`: creates authenticated session, redirects to `/`
5. If callback returns `None`: denies access

## Protected Endpoints

All other Chainlit endpoints (including WebSocket connections for chat) require an authenticated session. Without one:
- Browser requests: redirected to `/auth/oauth/azure-ad`
- API/WebSocket requests: receive HTTP 401

## Application-Level Contract

### `@cl.oauth_callback`

```python
def oauth_callback(
    provider_id: str,      # "azure-ad"
    token: str,            # Access token from Entra
    raw_user_data: dict,   # User profile from MS Graph /me
    default_user: cl.User, # Pre-populated User object
) -> cl.User | None:
    # Return cl.User to authorize, None to deny
```

**Contract for 004-entra-auth**: Returns `default_user` for all `azure-ad` provider calls (FR-003: all authenticated tenant users are authorized).
