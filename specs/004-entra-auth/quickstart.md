# Quickstart: Microsoft Entra Authentication Setup

**Feature**: 004-entra-auth | **Date**: 2026-03-09

## Prerequisites

- Access to Microsoft Entra admin center (https://entra.microsoft.com)
- Admin or Application Developer role in the target tenant

## Step 1: Create App Registration in Entra

1. Go to **Microsoft Entra admin center** → **Applications** → **App registrations** → **New registration**
2. Fill in:
   - **Name**: `CustomerDeepResearchDemo`
   - **Supported account types**: "Accounts in this organizational directory only" (single tenant)
   - **Redirect URI**: Select "Web" and enter:
     - For local dev: `http://localhost:8000/auth/oauth/azure-ad/callback`
3. Click **Register**
4. Note the **Application (client) ID** from the overview page

## Step 2: Create Client Secret

1. In the app registration, go to **Certificates & secrets** → **Client secrets** → **New client secret**
2. Add a description (e.g., "Chainlit auth") and select an expiry
3. Click **Add**
4. Copy the **Value** immediately (it won't be shown again)

## Step 3: Add Production Redirect URI (when deploying)

1. Go to **Authentication** → **Add a platform** or edit existing Web redirect URIs
2. Add: `https://<production-url>/auth/oauth/azure-ad/callback`

## Step 4: Update .env File

Replace the existing `AUTH_MICROSOFT_ENTRA_ID_*` values in `.env`:

```env
AUTH_MICROSOFT_ENTRA_ID_ID=<Application (client) ID from Step 1>
AUTH_MICROSOFT_ENTRA_ID_SECRET=<Client secret Value from Step 2>
AUTH_MICROSOFT_ENTRA_ID_TENANT_ID=da4c505d-17db-4943-854d-90dabcb41554
```

The tenant ID remains the same since both apps are in the same tenant.

## Step 5: Run the Application

```bash
uv run chainlit run src/app.py --host 0.0.0.0 --port 8000
```

Navigate to `http://localhost:8000` — you should be redirected to the Microsoft sign-in page.

## Verification Checklist

- [ ] Navigating to `http://localhost:8000` redirects to Microsoft sign-in
- [ ] After signing in, you land on the chatbot and can send messages
- [ ] Refreshing the page does not require re-authentication
- [ ] The logout button appears in the Chainlit UI header
- [ ] Clicking logout returns you to the sign-in page
- [ ] Direct API requests without auth receive a 401 or redirect
