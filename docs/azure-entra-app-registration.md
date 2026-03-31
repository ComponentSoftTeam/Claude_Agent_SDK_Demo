# Azure Entra ID App Registration Guide

This guide walks through registering CompOffice as an application in Microsoft Entra ID (formerly Azure AD) so that users can sign in with their Microsoft 365 accounts.

## 1. Create the App Registration

1. Go to the [Azure Portal](https://portal.azure.com)
2. Navigate to **Microsoft Entra ID** > **App registrations** > **New registration**
3. Fill in:
   - **Name**: `CompOffice` (or `CompOffice-Dev` for development)
   - **Supported account types**: "Accounts in this organizational directory only" (single tenant)
   - **Redirect URI**: Select **Web** and enter:
     - For local development: `http://localhost:3000/api/auth/callback/microsoft-entra-id`
     - For production: `https://your-domain.com/api/auth/callback/microsoft-entra-id`
4. Click **Register**

## 2. Note the Application IDs

After registration, you'll land on the app's **Overview** page. Copy these values:

| Azure Portal Field      | Environment Variable                |
| ----------------------- | ----------------------------------- |
| Application (client) ID | `AUTH_MICROSOFT_ENTRA_ID_ID`        |
| Directory (tenant) ID   | `AUTH_MICROSOFT_ENTRA_ID_TENANT_ID` |

## 3. Create a Client Secret

1. Go to **Certificates & secrets** > **Client secrets** > **New client secret**
2. Add a description (e.g., `CompOffice Auth`) and choose an expiry (recommended: 12 or 24 months)
3. Click **Add**
4. Copy the **Value** immediately (it won't be shown again)

| Azure Portal Field | Environment Variable             |
| ------------------ | -------------------------------- |
| Secret Value       | `AUTH_MICROSOFT_ENTRA_ID_SECRET` |

## 4. Configure API Permissions

CompOffice queries Microsoft Graph at login time to resolve the user's role from Azure AD Security Group membership. Two delegated permissions are required:

1. Go to **API permissions**
2. Ensure the following **Microsoft Graph** delegated permissions are listed:
   - **User.Read** — reads the signed-in user's profile (added by default)
   - **GroupMember.Read.All** — reads the user's group memberships for role resolution
3. To add `GroupMember.Read.All`:
   - Click **Add a permission** > **Microsoft Graph** > **Delegated permissions**
   - Search for `GroupMember.Read.All` and select it
   - Click **Add permissions**
4. Click **Grant admin consent for [your tenant]** — this is required for `GroupMember.Read.All`

> **Why GroupMember.Read.All?** At login, the app calls `GET /me/memberOf` on Microsoft Graph using the user's access token to determine which CompOffice Security Group they belong to. This resolves their role and sets the `isAuthorized` flag automatically.

## 5. Configure Redirect URIs

If you need multiple environments (dev, staging, production):

1. Go to **Authentication** > **Web** > **Redirect URIs**
2. Add all callback URLs:
   - `http://localhost:3000/api/auth/callback/microsoft-entra-id` (local dev)
   - `http://localhost:3005/api/auth/callback/microsoft-entra-id` (E2E tests, if needed)
   - `https://your-staging-domain.com/api/auth/callback/microsoft-entra-id`
   - `https://your-production-domain.com/api/auth/callback/microsoft-entra-id`
3. Click **Save**

The callback path `/api/auth/callback/microsoft-entra-id` is determined by NextAuth.js v5 and must match exactly.

## 6. Set Environment Variables

Add the following to your `.env.local` file:

```env
AUTH_SECRET=<generate-a-random-string>
AUTH_MICROSOFT_ENTRA_ID_ID=<application-client-id>
AUTH_MICROSOFT_ENTRA_ID_SECRET=<client-secret-value>
AUTH_MICROSOFT_ENTRA_ID_TENANT_ID=<directory-tenant-id>
AUTH_TRUST_HOST=true
```

To generate `AUTH_SECRET`, run:

```bash
npx auth secret
```

Or use any random string generator (minimum 32 characters).

## 7. Verify the Setup

1. Start the dev server: `pnpm dev`
2. Open `http://localhost:3000` — you should be redirected to `/sign-in`
3. Click "Sign in with Microsoft"
4. You should be redirected to Microsoft's login page
5. After signing in:
   - If your account is in a CompOffice Security Group → you land on the home page
   - If your account is not in any CompOffice Security Group → you are redirected to `/unauthorized`
6. Check the database: a new row should appear in the `users` and `accounts` tables
   - `isAuthorized = 1` and `role` set to your group's role if you're in a CompOffice group
   - `isAuthorized = 0` if you're not in any CompOffice group

## Troubleshooting

| Issue                                                | Likely Cause                 | Fix                                                                                                            |
| ---------------------------------------------------- | ---------------------------- | -------------------------------------------------------------------------------------------------------------- |
| "AADSTS50011: The redirect URI does not match"       | Callback URL mismatch        | Verify the redirect URI in Azure matches exactly: `http://localhost:3000/api/auth/callback/microsoft-entra-id` |
| "AADSTS700016: Application not found"                | Wrong client ID              | Double-check `AUTH_MICROSOFT_ENTRA_ID_ID`                                                                      |
| "AADSTS7000215: Invalid client secret"               | Wrong or expired secret      | Regenerate the client secret in Azure and update `AUTH_MICROSOFT_ENTRA_ID_SECRET`                              |
| "AADSTS50020: User account does not exist in tenant" | Wrong tenant or account type | Verify `AUTH_MICROSOFT_ENTRA_ID_TENANT_ID` and that the user belongs to the tenant                             |
| Sign-in works but app shows errors                   | Missing auth tables          | Run the SQL migration from `docs/auth-database-migration.md`                                                   |
| User signs in but sees "Access Denied" page          | Not in any CompOffice group  | Add the user to the appropriate `CompOffice_*` Azure AD Security Group                                         |
| User is authorized but has wrong permissions         | In wrong Security Group      | Move the user to the correct `CompOffice_*` Azure AD Security Group; changes take effect on next login         |
| Graph API call fails at login                        | Missing admin consent        | Grant admin consent for `GroupMember.Read.All` in the Azure portal (step 4 above)                              |

## Security Notes

- Never commit `.env.local` to version control (it's in `.gitignore` by default)
- Rotate client secrets before they expire
- Use separate app registrations for development and production environments
- The `AUTH_TRUST_HOST=true` setting is needed for environments behind proxies; in production, consider setting `AUTH_URL` explicitly instead

## User Authorization Model

CompOffice uses Azure AD Security Groups as the single source of truth for both authentication and authorization:

1. **Authentication** — The user proves their identity via Entra ID (handled by the app registration above)
2. **Authorization** — Resolved automatically from Azure AD Security Group membership at login

At login, the application calls Microsoft Graph to check which CompOffice Security Groups the user belongs to. The resolved role and authorization status are stored in the database and refreshed on every login.

### CompOffice Security Groups

| Security Group            | Role         | Access Level                                           |
| ------------------------- | ------------ | ------------------------------------------------------ |
| `CompOffice_Super`        | Super        | Full access to all entities                            |
| `CompOffice_Finance`      | Finance      | Full access to financial entities, view-only elsewhere |
| `CompOffice_Operation`    | Operation    | Full access except financial entities                  |
| `CompOffice_Coordination` | Coordination | Full access except financial entities                  |
| `CompOffice_Support`      | Support      | View-only access to most entities                      |
| `CompOffice_Instructor`   | Instructor   | View-only access to calendar only                      |
| `CompOffice_Teszt`        | Teszt        | Full access to all entities (test role)                |

### Granting Access

Add the user to the appropriate Azure AD Security Group. The change takes effect on their next login — no database changes are needed.

### Revoking Access

Remove the user from all `CompOffice_*` Azure AD Security Groups. On their next login, `isAuthorized` will be set to `0` and they will see the "Access Denied" page.

### Changing a User's Role

Move the user to a different `CompOffice_*` Security Group. If a user belongs to multiple groups, the highest-privilege role wins (Super > Finance > Operation > Coordination > Support > Instructor > Teszt). Changes take effect on next login.
