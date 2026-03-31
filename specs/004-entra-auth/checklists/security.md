# Security & Authentication Checklist: Microsoft Entra Authentication

**Purpose**: Validate completeness, clarity, and consistency of authentication requirements before implementation
**Created**: 2026-03-09
**Feature**: [spec.md](../spec.md)

## Requirement Completeness

- [x] CHK001 - Are all three required env vars (`AUTH_MICROSOFT_ENTRA_ID_TENANT_ID`, `AUTH_MICROSOFT_ENTRA_ID_ID`, `AUTH_MICROSOFT_ENTRA_ID_SECRET`) documented with their purpose and source? [Completeness, Spec §FR-002]
- [x] CHK002 - Are the Entra app registration prerequisites (name, account type, redirect URIs, API permissions) fully specified? [Completeness, Spec §Assumptions, §FR-012]
- [x] CHK003 - Is the OAuth callback URL pattern explicitly documented for both local dev and production environments? [Completeness, Spec §Assumptions]
- [x] CHK004 - Are requirements defined for what user profile data is captured from the Entra token (name, email, UPN)? [Completeness, Spec §Key Entities]
- [x] CHK005 - Is the env var mapping strategy (`AUTH_MICROSOFT_ENTRA_ID_*` → `OAUTH_AZURE_AD_*`) documented as a requirement, not just an implementation detail? [Completeness, Spec §FR-010]

## Requirement Clarity

- [x] CHK006 - Is "clear error message" in FR-008 quantified with specific content or format expectations? [Clarity, Spec §FR-008] — now specifies "listing the missing variable name(s)"
- [x] CHK007 - Is "handle authentication service outages gracefully" in FR-009 defined with specific user-facing behavior (error page, retry prompt, fallback)? [Clarity, Spec §FR-009] — now specifies exact error message text
- [x] CHK008 - Is "sign-out mechanism" in FR-006 specified as local-only or including Entra-side single logout? [Clarity, Spec §FR-006] — now explicitly "local Chainlit session. Entra-side single logout is explicitly out of scope."
- [x] CHK009 - Is "reject or redirect" in FR-007 disambiguated — which endpoints redirect vs return HTTP 401? [Clarity, Spec §FR-007] — now specifies browser→redirect, non-browser→401
- [x] CHK010 - Is "user-friendly error message" for auth outages defined with specific wording or a message pattern? [Clarity, Spec §FR-009] — now specifies exact wording

## Requirement Consistency

- [x] CHK011 - Are session persistence requirements (SC-003: ≥1 hour) consistent with the existing Chainlit config (`session_timeout = 3600`)? [Consistency, Spec §SC-003]
- [x] CHK012 - Is the sign-out behavior in US3 consistent with FR-006? [Conflict resolved, Spec §US3 + §FR-006] — US3 now says "clears their local Chainlit session", matching FR-006
- [x] CHK013 - Are the edge case descriptions consistent with the functional requirements they map to? [Consistency, Spec §Edge Cases vs §FR-007/008/009] — edge cases now reference exact error messages and behaviors from FRs

## Acceptance Criteria Quality

- [x] CHK014 - Is SC-001 ("100% of chatbot endpoints") measurable — are all protected endpoints enumerated or defined by pattern? [Measurability, Spec §SC-001] — now specifies "page routes and WebSocket connections" verified by E2E test
- [x] CHK015 - Is SC-002 practically measurable — how is Entra interaction time excluded? [Measurability, Spec §SC-002] — rewritten to measure "application-side sign-in flow" (redirect + callback) at <2s, explicitly excluding Entra page
- [x] CHK016 - Can SC-004 be objectively verified? [Measurability, Spec §SC-004] — now specifies "non-zero exit code" and "log message naming the missing variable(s)"

## Scenario Coverage

- [x] CHK017 - Are requirements defined for the first-time sign-in flow (consent screen, permissions grant)? [Coverage, Spec §Edge Cases] — edge case added for consent screen
- [x] CHK018 - Are requirements specified for concurrent sessions from the same user (multiple tabs/browsers)? [Coverage, Spec §Edge Cases] — edge case added for multiple tabs
- [x] CHK019 - Are requirements defined for token refresh behavior when the access token expires mid-session? [Coverage, Spec §FR-013] — delegated to Chainlit built-in session management
- [ ] CHK020 - Are requirements specified for the behavior when a previously authenticated user's account is disabled/deleted in Entra? [Coverage, Gap — deferred: Entra-side account management is outside application control; standard OIDC token expiry handles this naturally]

## Edge Case Coverage

- [x] CHK021 - Is fallback behavior defined when the `.env` file exists but contains malformed values (e.g., empty strings, whitespace)? [Edge Case, Spec §FR-008] — now includes "whitespace-only"
- [x] CHK022 - Are requirements defined for behavior when the Entra app registration's client secret has expired? [Edge Case, Spec §Edge Cases] — edge case added with remediation guidance
- [x] CHK023 - Is behavior specified for users who authenticate from a different tenant? [Edge Case, Spec §Edge Cases + §FR-011] — single-tenant mode rejects; FR-011 mandates the setting
- [x] CHK024 - Are requirements defined for behavior when the callback URL is misconfigured in the Entra app registration? [Edge Case, Spec §Edge Cases] — edge case added; documented as deployment config issue

## Non-Functional Requirements

- [x] CHK025 - Are CSRF/state token requirements for the OAuth flow documented, or is Chainlit's built-in protection explicitly relied upon? [Security, Spec §Assumptions] — assumption added
- [x] CHK026 - Are HTTPS requirements for production explicitly stated (OAuth requires TLS for security)? [Security, Spec §Assumptions] — MUST HTTPS in production now stated
- [x] CHK027 - Is the `OAUTH_AZURE_AD_ENABLE_SINGLE_TENANT` setting documented as a requirement to restrict access to the configured tenant only? [Security, Spec §FR-011]
- [x] CHK028 - Are logging/audit requirements defined for authentication events (sign-in, sign-out, failed attempts)? [Observability, Spec §Assumptions] — Chainlit default logging; no additional audit logging required

## Dependencies & Assumptions

- [x] CHK029 - Is the assumption that Chainlit's built-in OAuth handles all token exchange and validation explicitly documented? [Assumption, Spec §Assumptions]
- [x] CHK030 - Are the Entra app registration API permissions (`User.Read` delegated scope) specified as a requirement? [Dependency, Spec §FR-012]
- [x] CHK031 - Is the dependency on Chainlit's specific OAuth env var naming convention documented? [Dependency, Spec §FR-010]
- [x] CHK032 - Is the assumption about standard OIDC token lifetimes validated against the tenant's actual token lifetime policies? [Assumption, Spec §Assumptions]

## Notes

- 31 of 32 items resolved. CHK020 deferred (Entra-side account disablement is outside app control).
- Spec updated 2026-03-09: US3/FR-006 conflict resolved; FR-010–FR-013 added; edge cases expanded; success criteria tightened.
