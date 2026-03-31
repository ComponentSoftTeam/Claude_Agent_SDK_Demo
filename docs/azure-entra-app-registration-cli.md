# Azure Entra ID App Registration via Cloud Shell

This guide registers CompOffice as an Entra ID application using Azure CLI commands. Run these in [Azure Cloud Shell](https://shell.azure.com) (Bash) or any terminal with `az` installed and authenticated.

## Prerequisites

```bash
# Verify you're logged in and on the correct tenant
az account show --query "{tenant:tenantId, subscription:name}" -o table
```

If you need to switch tenants:

```bash
az login --tenant YOUR_TENANT_ID
```

## 1. Set Variables

```bash
APP_NAME="CompOffice"
# Adjust for your environment
REDIRECT_URI_DEV="http://localhost:3000/api/auth/callback/microsoft-entra-id"
REDIRECT_URI_E2E="http://localhost:3005/api/auth/callback/microsoft-entra-id"
REDIRECT_URI_STAGING="https://your-staging-domain.com/api/auth/callback/microsoft-entra-id"
REDIRECT_URI_PROD="https://your-domain.com/api/auth/callback/microsoft-entra-id"
```

## 2. Create the App Registration

```bash
APP_ID=$(az ad app create \
  --display-name "$APP_NAME" \
  --sign-in-audience "AzureADMyOrg" \
  --web-redirect-uris "$REDIRECT_URI_DEV" "$REDIRECT_URI_E2E" "$REDIRECT_URI_STAGING" "$REDIRECT_URI_PROD" \
  --query appId -o tsv)

echo "Application (client) ID: $APP_ID"
```

## 3. Get the Tenant ID

```bash
TENANT_ID=$(az account show --query tenantId -o tsv)
echo "Directory (tenant) ID: $TENANT_ID"
```

## 4. Create a Client Secret

```bash
SECRET=$(az ad app credential reset \
  --id "$APP_ID" \
  --display-name "CompOffice Auth" \
  --years 2 \
  --query password -o tsv)

echo "Client secret: $SECRET"
```

Copy the secret immediately — it cannot be retrieved again.

## 5. Add Microsoft Graph User.Read Permission

```bash
# Microsoft Graph app ID is always 00000003-0000-0000-c000-000000000000
# User.Read delegated permission ID is e1fe6dd8-ba31-4d61-89e7-88639da4683d
az ad app permission add \
  --id "$APP_ID" \
  --api 00000003-0000-0000-c000-000000000000 \
  --api-permissions e1fe6dd8-ba31-4d61-89e7-88639da4683d=Scope
```

Grant admin consent (requires Global Admin or Privileged Role Administrator):

```bash
az ad app permission admin-consent --id "$APP_ID"
```

## 6. Create the Service Principal

This makes the app visible under Enterprise Applications:

```bash
az ad sp create --id "$APP_ID"
```

## 7. (Optional) Require User Assignment

Restrict which users can sign in at the Azure level. This is optional — CompOffice already has its own `isAuthorized` gate in the database.

```bash
SP_OBJECT_ID=$(az ad sp show --id "$APP_ID" --query id -o tsv)

az rest --method PATCH \
  --uri "https://graph.microsoft.com/v1.0/servicePrincipals/$SP_OBJECT_ID" \
  --body '{"appRoleAssignmentRequired": true}'
```

## 8. Print Summary

```bash
echo ""
echo "=== Add these to .env.local ==="
echo "AUTH_MICROSOFT_ENTRA_ID_ID=$APP_ID"
echo "AUTH_MICROSOFT_ENTRA_ID_SECRET=$SECRET"
echo "AUTH_MICROSOFT_ENTRA_ID_TENANT_ID=$TENANT_ID"
echo "AUTH_TRUST_HOST=true"
echo ""
echo "Generate AUTH_SECRET with: npx auth secret"
```

## Full Script

For convenience, here's everything as a single copy-paste block:

```bash
#!/bin/bash
set -euo pipefail

APP_NAME="CompOffice"
REDIRECT_URI_DEV="http://localhost:3000/api/auth/callback/microsoft-entra-id"
REDIRECT_URI_PROD="https://your-domain.com/api/auth/callback/microsoft-entra-id"

# Create app registration
APP_ID=$(az ad app create \
  --display-name "$APP_NAME" \
  --sign-in-audience "AzureADMyOrg" \
  --web-redirect-uris "$REDIRECT_URI_DEV" "$REDIRECT_URI_PROD" \
  --query appId -o tsv)

# Get tenant ID
TENANT_ID=$(az account show --query tenantId -o tsv)

# Create client secret (2-year expiry)
SECRET=$(az ad app credential reset \
  --id "$APP_ID" \
  --display-name "CompOffice Auth" \
  --years 2 \
  --query password -o tsv)

# Add User.Read delegated permission
az ad app permission add \
  --id "$APP_ID" \
  --api 00000003-0000-0000-c000-000000000000 \
  --api-permissions e1fe6dd8-ba31-4d61-89e7-88639da4683d=Scope

# Grant admin consent
az ad app permission admin-consent --id "$APP_ID"

# Create service principal
az ad sp create --id "$APP_ID"

# Output
echo ""
echo "=== App Registration Complete ==="
echo "AUTH_MICROSOFT_ENTRA_ID_ID=$APP_ID"
echo "AUTH_MICROSOFT_ENTRA_ID_SECRET=$SECRET"
echo "AUTH_MICROSOFT_ENTRA_ID_TENANT_ID=$TENANT_ID"
echo "AUTH_TRUST_HOST=true"
```

## Cleanup

To delete the app registration if needed:

```bash
az ad app delete --id "$APP_ID"
```

## Next Steps

1. Add the printed values to `.env.local`
2. Generate `AUTH_SECRET` with `npx auth secret`
3. Run the database migration (see `docs/auth-database-migration.md`)
4. Start the dev server with `pnpm dev` and test sign-in
