# Feature Specification: Microsoft Entra Authentication

**Feature Branch**: `004-entra-auth`
**Created**: 2026-03-09
**Status**: Draft
**Input**: User description: "Add authentication to the app, based on Microsoft Entra. Use the value of the AUTH_MICROSOFT_ENTRA_ID_TENANT_ID env var from .env for the tenant ID. All authenticated user is authorized to use the app."

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Authenticated Access to Chatbot (Priority: P1)

A user navigates to the chatbot application in their browser. Before they can interact with the chatbot, they are redirected to a Microsoft Entra sign-in page where they authenticate with their organizational credentials. After successful authentication, they are redirected back to the chatbot and can begin chatting immediately. Their identity persists for the duration of their session.

**Why this priority**: Without authentication, the application is open to anyone. This is the core security gate that all other functionality depends on.

**Independent Test**: Can be fully tested by navigating to the app URL unauthenticated and verifying the redirect to Microsoft Entra sign-in, then signing in and confirming access to the chatbot.

**Acceptance Scenarios**:

1. **Given** a user who is not signed in, **When** they navigate to the chatbot URL, **Then** they are redirected to the Microsoft Entra sign-in page for the configured tenant.
2. **Given** a user on the Microsoft Entra sign-in page, **When** they enter valid organizational credentials, **Then** they are redirected back to the chatbot and can interact with it.
3. **Given** a user who has already signed in, **When** they refresh the page or navigate back within the same session, **Then** they remain authenticated and are not prompted to sign in again.

---

### User Story 2 - Rejected Access for Unauthenticated Requests (Priority: P1)

An unauthenticated user or automated client attempts to access the chatbot endpoints directly (bypassing the browser flow). The application rejects the request and does not expose any chatbot functionality.

**Why this priority**: Equally critical as US1 — the application must enforce authentication on all routes to prevent unauthorized access.

**Independent Test**: Can be tested by sending HTTP requests to the chatbot API or page endpoints without a valid session/token and verifying a 401/redirect response.

**Acceptance Scenarios**:

1. **Given** a request to any chatbot endpoint without a valid authentication token or session, **When** the server processes the request, **Then** it responds with an authentication challenge (redirect to sign-in or HTTP 401).
2. **Given** an expired or invalid authentication token, **When** the user attempts to interact with the chatbot, **Then** they are redirected to re-authenticate.

---

### User Story 3 - Sign Out (Priority: P2)

An authenticated user wants to end their session. They can sign out from the chatbot, which clears their local Chainlit session. Entra-side single logout (SLO) is not performed — the user's Microsoft session remains active.

**Why this priority**: Important for shared devices and security hygiene, but secondary to the core sign-in flow.

**Independent Test**: Can be tested by signing in, clicking sign out, and verifying that subsequent requests require re-authentication.

**Acceptance Scenarios**:

1. **Given** an authenticated user, **When** they initiate sign-out, **Then** their chatbot session is terminated and they are redirected to the sign-in page or a logged-out confirmation.
2. **Given** a user who has signed out, **When** they navigate back to the chatbot URL, **Then** they must authenticate again.

---

### Edge Cases

- What happens when the Microsoft Entra service is temporarily unavailable? The user sees an error page: "Authentication service is currently unavailable. Please try again later."
- What happens when a user's account exists in a different tenant? Single-tenant mode rejects the attempt; Entra displays its standard "not authorized" error.
- What happens when the session expires mid-conversation? The next interaction prompts re-authentication; conversation history is preserved where possible via the Agent SDK session.
- What happens when the `AUTH_MICROSOFT_ENTRA_ID_*` environment variables are missing, empty, or whitespace-only? The application fails to start with an error message naming the missing variable(s).
- What happens when the Entra app registration's client secret has expired? Entra rejects the token exchange; the user sees the auth-unavailable error page. The fix is to rotate the secret in Entra and update `.env`.
- What happens when a user opens multiple browser tabs? Each tab shares the same authenticated Chainlit session; all tabs remain functional.
- What happens on first-time sign-in when consent is required? Entra displays its standard consent screen for the `User.Read` permission; the user grants it once.
- What happens when the callback URL is misconfigured in the Entra app registration? Entra rejects the redirect and displays its own error page. This is a deployment configuration issue, not an application error.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: The application MUST require Microsoft Entra authentication before granting access to any chatbot functionality.
- **FR-002**: The application MUST use the existing `AUTH_MICROSOFT_ENTRA_ID_*` environment variables from the `.env` file to configure the Entra identity provider: `AUTH_MICROSOFT_ENTRA_ID_TENANT_ID` (tenant), `AUTH_MICROSOFT_ENTRA_ID_ID` (client ID), and `AUTH_MICROSOFT_ENTRA_ID_SECRET` (client secret).
- **FR-003**: All users who successfully authenticate against the configured Entra tenant MUST be authorized to use the application (no role-based restrictions).
- **FR-004**: The application MUST redirect browser requests from unauthenticated users to the Microsoft Entra sign-in page automatically. Non-browser requests (API/WebSocket) without a valid session MUST receive HTTP 401.
- **FR-005**: The application MUST maintain the user's authenticated session across page refreshes within the same browser session.
- **FR-006**: The application MUST provide a sign-out mechanism that clears the local Chainlit session. Entra-side single logout is explicitly out of scope.
- **FR-007**: The application MUST fail to start with a clear error message listing the missing variable name(s) if any of the required `AUTH_MICROSOFT_ENTRA_ID_*` environment variables (`AUTH_MICROSOFT_ENTRA_ID_TENANT_ID`, `AUTH_MICROSOFT_ENTRA_ID_ID`, `AUTH_MICROSOFT_ENTRA_ID_SECRET`) are not set, empty, or whitespace-only.
- **FR-008**: The application MUST handle authentication service outages by displaying an error page stating "Authentication service is currently unavailable. Please try again later." No chatbot functionality is exposed during an outage. This is handled natively by Chainlit when the OAuth provider is unreachable.
- **FR-009**: The application MUST map the project's `AUTH_MICROSOFT_ENTRA_ID_*` environment variables to Chainlit's expected `OAUTH_AZURE_AD_*` environment variables at startup, before the OAuth middleware initializes.
- **FR-010**: The application MUST configure single-tenant mode (`OAUTH_AZURE_AD_ENABLE_SINGLE_TENANT=true`) to restrict authentication to the configured tenant only.
- **FR-011**: The Entra app registration MUST request the `User.Read` delegated permission (Microsoft Graph) to retrieve user profile data (display name, email).
- **FR-012**: Token refresh and session lifecycle MUST be delegated to Chainlit's built-in OAuth session management. No custom token refresh logic is required.

### Key Entities

- **Authenticated User**: A person who has signed in via Microsoft Entra. Identified by their Entra profile (name, email). No additional user data is stored by the application.
- **Session**: A transient authentication state linking the browser to a verified Entra identity. Expires based on standard token lifetimes.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: All chatbot endpoints (page routes and WebSocket connections) return an authentication challenge (redirect or HTTP 401) when accessed without valid credentials. Verified by E2E test.
- **SC-002**: The application-side sign-in flow (redirect to Entra and callback processing after Entra returns) completes in under 2 seconds. Entra's own sign-in page latency is excluded as it is outside application control.
- **SC-003**: Authenticated sessions persist across page refreshes without requiring re-authentication for at least 1 hour.
- **SC-004**: The application starts successfully when all three `AUTH_MICROSOFT_ENTRA_ID_*` variables are correctly configured, and exits with a non-zero status code and a log message naming the missing variable(s) when any are absent.

## Assumptions

- The application is deployed in an environment where users have Microsoft Entra (Azure AD) accounts in the configured tenant.
- A new app registration named "CustomerDeepResearchDemo" must be created in the Microsoft Entra tenant. The resulting client ID and client secret must be set in the `.env` file as `AUTH_MICROSOFT_ENTRA_ID_ID` and `AUTH_MICROSOFT_ENTRA_ID_SECRET` respectively (replacing any existing values from the previous app). `AUTH_MICROSOFT_ENTRA_ID_TENANT_ID` remains the same tenant.
- The new app registration must have the chatbot's callback URL configured as a redirect URI: `http://localhost:8000/auth/oauth/azure-ad/callback` for local dev, `https://<production-url>/auth/oauth/azure-ad/callback` for production.
- Standard OAuth 2.0 / OpenID Connect token lifetimes managed by Entra are acceptable (no custom token lifetime policies required).
- The chatbot MUST be served over HTTPS in production (OAuth 2.0 security requirement). Local development may use HTTP on localhost.
- Chainlit's built-in OAuth middleware handles CSRF protection (state parameter), token exchange, and session cookie management. No custom security middleware is needed.
- Authentication events (sign-in, sign-out) are logged by Chainlit at its default log level. No additional audit logging is required for this feature.
