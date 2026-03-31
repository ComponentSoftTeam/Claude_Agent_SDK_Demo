# Deploying Customer Deep Research to Azure Container Apps (Bash)

This guide covers building a Docker image for the Customer Deep Research chatbot (Python / Chainlit / Claude Agent SDK), pushing it to Azure Container Registry (ACR), and deploying it to Azure Container Apps using Bash — either from [Azure Cloud Shell](https://shell.azure.com) or a local Linux/macOS terminal.

## Prerequisites

- Azure subscription with Contributor access
- App registration completed (see `docs/azure-entra-app-registration-cli.md`)
- Source code pushed to a Git repo accessible from Cloud Shell
- Docker Desktop (or Docker Engine) installed locally for Option B
- A `.env` file with all required secrets (see step 5 for the full list)

## 1. Set Variables

Source these from your `.env` file or set them manually:

```bash
RESOURCE_GROUP="customerdemo-rg"
LOCATION="westeurope"
ACR_NAME="customerdemoacr"
CONTAINER_APP_NAME="customerdemo"
CONTAINER_ENV_NAME="customerdemo-env"
IMAGE_NAME="customerdemo"
IMAGE_TAG=$(date +%Y%m%d%H%M)
```

## 2. Create Resource Group

```bash
az group create --name "$RESOURCE_GROUP" --location "$LOCATION"
```

## 3. Create Azure Container Registry

```bash
az acr create \
  --resource-group "$RESOURCE_GROUP" \
  --name "$ACR_NAME" \
  --sku Basic \
  --admin-enabled true
```

Get the login server and credentials:

```bash
ACR_LOGIN_SERVER=$(az acr show --name "$ACR_NAME" --query loginServer -o tsv)
ACR_PASSWORD=$(az acr credential show --name "$ACR_NAME" --query "passwords[0].value" -o tsv)

echo "ACR Login Server: $ACR_LOGIN_SERVER"
```

## 4. Prepare the Application

Run these steps locally in your project directory before building the image.

### 4a. Create the Dockerfile

The image needs both **Python 3.12** (for Chainlit + the eodhd MCP server) and **Node.js** (for the ms365 and mssql MCP servers which run via `node` / `npx`).

```bash
cat > Dockerfile << 'DOCKERFILE'
FROM python:3.12-slim AS base

# --- Install Node.js (needed by ms365 and mssql MCP servers) ---
RUN apt-get update && \
    apt-get install -y --no-install-recommends curl gnupg && \
    curl -fsSL https://deb.nodesource.com/setup_22.x | bash - && \
    apt-get install -y --no-install-recommends nodejs && \
    apt-get purge -y gnupg && \
    apt-get autoremove -y && \
    rm -rf /var/lib/apt/lists/*

# --- Install uv (fast Python package manager) ---
COPY --from=ghcr.io/astral-sh/uv:latest /uv /usr/local/bin/uv

WORKDIR /app

# --- Install Python dependencies ---
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev

# --- Copy application source ---
COPY src/ ./src/
COPY .chainlit/ ./.chainlit/
COPY .mcp.json ./

# --- Copy MCP server files ---
# eodhd MCP server (Python-based, runs via python3)
COPY eodhd-mcp-server/ ./eodhd-mcp-server/

# ms365 MCP server (Node.js-based, pre-built dist + node_modules)
COPY ms365/ ./ms365/

# MCP wrapper scripts
COPY ms365-mcp-wrapper.sh mssql-mcp-wrapper.sh ./
RUN chmod +x ms365-mcp-wrapper.sh mssql-mcp-wrapper.sh

# --- Create non-root user ---
RUN groupadd --system --gid 1001 appuser && \
    useradd --system --uid 1001 --gid appuser appuser && \
    chown -R appuser:appuser /app

USER appuser

EXPOSE 8000

# --- Run Chainlit ---
CMD ["uv", "run", "chainlit", "run", "src/app.py", "--host", "0.0.0.0", "--port", "8000"]
DOCKERFILE
```

### 4b. Create `.dockerignore`

```bash
cat > .dockerignore << 'EOF'
.venv
__pycache__
*.pyc
.git
.env
.env.local
.env.example
.ruff_cache
.pytest_cache
.mypy_cache
playwright-report
test-results
tests/
specs/
.specify/
docs/
*.pdf
*.docx
*.mht
*.png
.claude/
.playwright-mcp/
ms365/node_modules/.cache
EOF
```

## 5. Build and Push the Image

### Option A: Build in ACR (Cloud Shell)

```bash
az acr build \
  --registry "$ACR_NAME" \
  --image "$IMAGE_NAME:$IMAGE_TAG" \
  .
```

### Option B: Build locally and push

Requires Docker Desktop installed locally.

```bash
# Log in to ACR
az acr login --name "$ACR_NAME"

ACR_LOGIN_SERVER=$(az acr show --name "$ACR_NAME" --query loginServer -o tsv)

# Build (no secrets baked in — they are injected at runtime)
docker build -t "$ACR_LOGIN_SERVER/$IMAGE_NAME:$IMAGE_TAG" .

# Push
docker push "$ACR_LOGIN_SERVER/$IMAGE_NAME:$IMAGE_TAG"
```

## 6. Create Container Apps Environment

```bash
az containerapp env create \
  --name "$CONTAINER_ENV_NAME" \
  --resource-group "$RESOURCE_GROUP" \
  --location "$LOCATION"
```

## 7. Deploy the Container App

All secrets are injected as runtime environment variables — never bake them into the image.

Load values from your `.env` file before running this command, or substitute them inline:

```bash
az containerapp create \
  --name "$CONTAINER_APP_NAME" \
  --resource-group "$RESOURCE_GROUP" \
  --environment "$CONTAINER_ENV_NAME" \
  --image "$ACR_LOGIN_SERVER/$IMAGE_NAME:$IMAGE_TAG" \
  --registry-server "$ACR_LOGIN_SERVER" \
  --registry-username "$ACR_NAME" \
  --registry-password "$ACR_PASSWORD" \
  --target-port 8000 \
  --ingress external \
  --min-replicas 1 \
  --max-replicas 5 \
  --cpu 2.0 \
  --memory 4Gi \
  --env-vars \
    ANTHROPIC_API_KEY="$ANTHROPIC_API_KEY" \
    EODHD_API_KEY="$EODHD_API_KEY" \
    AUTH_SECRET="$AUTH_SECRET" \
    AUTH_TRUST_HOST="true" \
    AUTH_MICROSOFT_ENTRA_ID_ID="$AUTH_MICROSOFT_ENTRA_ID_ID" \
    AUTH_MICROSOFT_ENTRA_ID_SECRET="$AUTH_MICROSOFT_ENTRA_ID_SECRET" \
    AUTH_MICROSOFT_ENTRA_ID_TENANT_ID="$AUTH_MICROSOFT_ENTRA_ID_TENANT_ID" \
    OAUTH_AZURE_AD_CLIENT_ID="$OAUTH_AZURE_AD_CLIENT_ID" \
    OAUTH_AZURE_AD_CLIENT_SECRET="$OAUTH_AZURE_AD_CLIENT_SECRET" \
    OAUTH_AZURE_AD_TENANT_ID="$OAUTH_AZURE_AD_TENANT_ID" \
    OAUTH_AZURE_AD_ENABLE_SINGLE_TENANT="true" \
    CHAINLIT_AUTH_SECRET="$CHAINLIT_AUTH_SECRET" \
    CLIMICROSOFT365_TENANT_ID="$CLIMICROSOFT365_TENANT_ID" \
    CLIMICROSOFT365_CLIENT_ID="$CLIMICROSOFT365_CLIENT_ID" \
    CLIMICROSOFT365_USER="$CLIMICROSOFT365_USER" \
    MS365_MCP_CLIENT_SECRET="$MS365_MCP_CLIENT_SECRET" \
    MS365_MCP_TENANT_ID="$MS365_MCP_TENANT_ID" \
    MS365_MCP_CLIENT_ID="$MS365_MCP_CLIENT_ID" \
    MS365_MCP_TARGET_USER="$MS365_MCP_TARGET_USER" \
    SQL_SERVER_NAME="$SQL_SERVER_NAME" \
    SQL_SERVER_DATABASE="$SQL_SERVER_DATABASE" \
    SQL_SERVER_USER="$SQL_SERVER_USER" \
    SQL_SERVER_PASSWORD="$SQL_SERVER_PASSWORD" \
    CHAINLIT_URL="$CHAINLIT_PROD_URL"
```

> **Resource sizing:** Each user session spawns a persistent `claude` subprocess plus MCP server processes (ms365, mssql, eodhd, etc.). With 3 concurrent users, that's 15-20+ processes. The minimum recommended resources are **2 CPU / 4Gi memory**. With 1 CPU / 2Gi, concurrent users will cause OOM kills (exit code -9).

## 8. Configure Health Probes

Azure Container Apps uses health probes to manage container lifecycle. Without proper probe configuration, the default startup probe may kill the container before Chainlit finishes initializing (manifests as exit code -9 / SIGKILL).

```bash
# Create a YAML file with probe configuration.
# IMPORTANT: The YAML replaces the entire container spec — you MUST include
# env vars, resources, AND probes. Omitting env vars will wipe them and crash
# the app with "Missing or empty auth env vars" (exit code 1).
cat > probes.yaml << 'EOF'
properties:
  template:
    containers:
      - name: customerdemo
        image: customerdemoacr.azurecr.io/customerdemo:$IMAGE_TAG
        resources:
          cpu: 2.0
          memory: 4Gi
        env:
          # ... ALL env vars from step 7 must be listed here ...
        probes:
          - type: startup
            httpGet:
              path: /
              port: 8000
            initialDelaySeconds: 5
            periodSeconds: 10
            timeoutSeconds: 5
            failureThreshold: 12
          - type: liveness
            httpGet:
              path: /
              port: 8000
            initialDelaySeconds: 0
            periodSeconds: 30
            timeoutSeconds: 5
            failureThreshold: 3
          - type: readiness
            httpGet:
              path: /
              port: 8000
            initialDelaySeconds: 0
            periodSeconds: 10
            timeoutSeconds: 5
            failureThreshold: 3
EOF

az containerapp update \
  --name "$CONTAINER_APP_NAME" \
  --resource-group "$RESOURCE_GROUP" \
  --yaml probes.yaml \
  --revision-suffix "probes$(date +%s)"
```

**Probe purposes:**

| Probe | Purpose | Effect on failure |
| --- | --- | --- |
| **Startup** | Wait for app to boot (up to ~125s) | Container killed and restarted |
| **Liveness** | Detect hung/crashed app (checks every 30s) | Container restarted after 3 failures (90s) |
| **Readiness** | Stop routing traffic if overloaded (checks every 10s) | Traffic paused, no restart — resumes when probe passes |

## 9. Configure Scaling and Sticky Sessions

Chainlit uses Socket.IO (WebSocket) which stores session state in memory. When multiple replicas are running, all requests from the same user **must** reach the same replica. Without sticky sessions, users see "Could not reach the server" errors because the WebSocket handshake goes to one replica but subsequent messages hit another.

```bash
# Enable sticky sessions (required for Socket.IO / WebSocket)
az containerapp ingress sticky-sessions set \
  --name "$CONTAINER_APP_NAME" \
  --resource-group "$RESOURCE_GROUP" \
  --affinity sticky

# Configure HTTP-based autoscaling
az containerapp update \
  --name "$CONTAINER_APP_NAME" \
  --resource-group "$RESOURCE_GROUP" \
  --min-replicas 1 --max-replicas 5 \
  --scale-rule-name http-rule \
  --scale-rule-type http \
  --scale-rule-http-concurrency 2 \
  --revision-suffix "scale$(date +%s)"
```

> **Concurrency 2** means a new replica spins up for every 2 concurrent users, up to 5 replicas (10 concurrent users max). This keeps per-replica memory usage manageable since each user session runs multiple subprocesses.

## 10. Get the App URL

```bash
APP_URL=$(az containerapp show \
  --name "$CONTAINER_APP_NAME" \
  --resource-group "$RESOURCE_GROUP" \
  --query "properties.configuration.ingress.fqdn" -o tsv)

echo "App URL: https://$APP_URL"
```

## 11. Update Entra ID Redirect URI

Chainlit's Azure AD OAuth callback is at `/auth/oauth/azure-ad/callback`:

```bash
EXISTING_URIS=$(az ad app show --id "$AUTH_MICROSOFT_ENTRA_ID_ID" \
  --query "web.redirectUris" -o tsv)

az ad app update --id "$AUTH_MICROSOFT_ENTRA_ID_ID" \
  --web-redirect-uris \
    $EXISTING_URIS \
    "https://$APP_URL/auth/oauth/azure-ad/callback"
```

## 12. (Optional) Set Up Custom Domain

```bash
az containerapp hostname add \
  --name "$CONTAINER_APP_NAME" \
  --resource-group "$RESOURCE_GROUP" \
  --hostname "customerdemo.yourdomain.com"

az containerapp hostname bind \
  --name "$CONTAINER_APP_NAME" \
  --resource-group "$RESOURCE_GROUP" \
  --hostname "customerdemo.yourdomain.com" \
  --environment "$CONTAINER_ENV_NAME" \
  --validation-method CNAME
```

Remember to update the Entra ID redirect URI if you use a custom domain.

## Updating the Deployment

```bash
# Rebuild in ACR
az acr build \
  --registry "$ACR_NAME" \
  --image "$IMAGE_NAME:$IMAGE_TAG" \
  .

# Update the container app to pull the new image
# IMPORTANT: Always use --revision-suffix with a unique value — same image tag
# won't trigger a new revision otherwise.
az containerapp update \
  --name "$CONTAINER_APP_NAME" \
  --resource-group "$RESOURCE_GROUP" \
  --image "$ACR_LOGIN_SERVER/$IMAGE_NAME:$IMAGE_TAG" \
  --revision-suffix "deploy$(date +%s)"
```

> **Warning:** If you need to update probes or resources via `--yaml`, the YAML **replaces the entire container spec**. You must include all env vars, resources, and probes in the YAML — omitting env vars will wipe them and crash the app. Always retrieve the current env vars first with:
> ```bash
> az containerapp revision show --name "$CONTAINER_APP_NAME" \
>   --resource-group "$RESOURCE_GROUP" \
>   --revision <current-revision> \
>   --query "properties.template.containers[0].env" -o json
> ```

## Viewing Logs

```bash
# Stream live application logs
az containerapp logs show \
  --name "$CONTAINER_APP_NAME" \
  --resource-group "$RESOURCE_GROUP" \
  --type console \
  --follow

# View recent application logs
az containerapp logs show \
  --name "$CONTAINER_APP_NAME" \
  --resource-group "$RESOURCE_GROUP" \
  --type console

# View system logs (probe failures, OOM kills, container restarts)
az containerapp logs show \
  --name "$CONTAINER_APP_NAME" \
  --resource-group "$RESOURCE_GROUP" \
  --type system

# Check revision status (useful when a deployment fails)
az containerapp revision list \
  --name "$CONTAINER_APP_NAME" \
  --resource-group "$RESOURCE_GROUP" \
  --query "[].{name:name, running:properties.runningState, traffic:properties.trafficWeight}" \
  -o table

# Check current resource allocation and probes
az containerapp show \
  --name "$CONTAINER_APP_NAME" \
  --resource-group "$RESOURCE_GROUP" \
  --query "properties.template.containers[0].{resources: resources, probes: probes}" \
  -o json
```

## Stopping the Container App

```bash
az containerapp update \
  --name "$CONTAINER_APP_NAME" \
  --resource-group "$RESOURCE_GROUP" \
  --min-replicas 0 \
  --max-replicas 1
```

## Restarting the Container App

```bash
az containerapp update \
  --name "$CONTAINER_APP_NAME" \
  --resource-group "$RESOURCE_GROUP" \
  --min-replicas 1 \
  --max-replicas 5
```

## Automatically scaling down the Container App

```bash
az containerapp update \
  --name "$CONTAINER_APP_NAME" \
  --resource-group "$RESOURCE_GROUP" \
  --min-replicas 0 \
  --max-replicas 5 \
  --scale-rule-name "http-rule" \
  --scale-rule-type "http" \
  --scale-rule-http-concurrency 2
```

## Cleanup

```bash
az group delete --name "$RESOURCE_GROUP" --yes --no-wait
```

## Troubleshooting

| Issue | Likely Cause | Fix |
| --- | --- | --- |
| Container keeps restarting | Missing env vars (ANTHROPIC_API_KEY, auth vars, etc.) | Check logs with `az containerapp logs show`, verify all env vars from step 7 |
| Exit code -9 (SIGKILL) | OOM kill or startup probe timeout | Increase memory to 4Gi+ and configure startup probe with higher `failureThreshold` (see step 8) |
| Exit code 1 after YAML update | `--yaml` wiped env vars | YAML replaces the entire container spec — must include all env vars. Retrieve from working revision first |
| "Could not reach the server" in Chainlit UI | Stale WebSocket session or missing sticky sessions | Enable sticky sessions (`az containerapp ingress sticky-sessions set --affinity sticky`), hard-refresh browser (`Ctrl+Shift+R`) |
| "Probe of StartUp failed" in system logs | App takes too long to boot | Configure startup probe: `initialDelaySeconds: 5`, `periodSeconds: 10`, `failureThreshold: 12` (~125s grace) |
| New revision Failed, site down | Single revision mode routes 100% traffic to latest (even if failed) | Redeploy with a fixed revision. To check: `az containerapp revision list ... -o table` |
| Auth redirect fails | Redirect URI not registered | Add `https://<app-url>/auth/oauth/azure-ad/callback` to Entra ID app |
| `uv sync` fails during build | Lock file out of sync with pyproject.toml | Run `uv lock` locally and commit `uv.lock` |
| MCP server subprocess crashes | Missing Node.js or env vars for MS365/MSSQL | Check that Node.js is installed in image and `SQL_SERVER_*` / `MS365_MCP_*` vars are set |
| 502 Bad Gateway | App not listening on correct port | Verify Chainlit runs on port 8000 and `--target-port 8000` is set |
| OAuth login shows blank page | `CHAINLIT_AUTH_SECRET` not set | Ensure `CHAINLIT_AUTH_SECRET` env var is provided at runtime |
