# Azure Container Apps Deployment - Debugging Log

**Date:** 2026-03-10

## Issues Fixed

### 1. `uv` cache permission denied

**Symptom:** Container crashed immediately on startup with:
```
error: Failed to initialize cache at `/home/appuser/.cache/uv`
Caused by: failed to create directory `/home/appuser/.cache/uv`: Permission denied (os error 13)
```

**Root cause:** The `useradd --system` command does not create a home directory by default. At build time, `uv sync` runs as root (no issue), but at runtime `uv run` executes as `appuser` and tries to create its cache under a non-existent home directory.

**Fix in `Dockerfile`:**
```dockerfile
RUN groupadd --system --gid 1001 appuser && \
    useradd --system --uid 1001 --gid appuser --create-home appuser && \
    mkdir -p /home/appuser/.cache/uv && \
    chown -R appuser:appuser /app /home/appuser
```

Key changes:
- Added `--create-home` to `useradd`
- Explicitly created `/home/appuser/.cache/uv`
- Ensured ownership of both `/app` and `/home/appuser`

---

### 2. Azure Container Apps not picking up new image

**Symptom:** After pushing a new image with the same `latest` tag, `az containerapp update` reported success but the revision name stayed the same (`customerdemo--mf0swjb`), and the old broken code was still running.

**Root cause:** When the image reference (`registry/image:tag`) doesn't change, Azure Container Apps may skip creating a new revision.

**Fix:** Force a new revision with a unique suffix:
```bash
az containerapp update \
  --name "$CONTAINER_APP_NAME" \
  --resource-group "$RESOURCE_GROUP" \
  --image "$ACR_LOGIN_SERVER/$IMAGE_NAME:$IMAGE_TAG" \
  --revision-suffix "fix$(date +%s)"
```

**Lesson:** Always use `--revision-suffix` with a unique value (e.g., timestamp) when redeploying with the same image tag.

---

### 3. OAuth redirect URI using `http://` instead of `https://`

**Symptom:** Clicking "Continue with Microsoft" redirected to Azure AD with `redirect_uri=http://...` which didn't match the `https://` URI registered in the Azure AD app registration, causing error `AADSTS50011`.

**Root cause:** Chainlit runs behind Azure Container Apps' HTTPS reverse proxy but sees incoming requests as `http://` (the proxy terminates TLS). Chainlit's `get_user_facing_url()` function in `server.py` uses the request URL scheme by default.

**Fix:** Set the `CHAINLIT_URL` environment variable on the container:
```bash
az containerapp update \
  --name "$CONTAINER_APP_NAME" \
  --resource-group "$RESOURCE_GROUP" \
  --set-env-vars "CHAINLIT_URL=https://customerdemo.gentlestone-756a4b9e.uksouth.azurecontainerapps.io"
```

**How it works (from Chainlit source `server.py:438-458`):**
```python
def get_user_facing_url(url: URL):
    chainlit_url = os.environ.get("CHAINLIT_URL")
    if not chainlit_url:
        # No config, keeps the URL as-is (http:// from proxy)
        return url.replace(query="", fragment="").__str__()
    # Uses the configured URL with the original path
    config_url = URL(chainlit_url).replace(query="", fragment="")
    return config_url.__str__() + url.path
```

**Note:** `AUTH_URL` (from Auth.js/NextAuth conventions) does **not** work for this purpose. Chainlit specifically reads `CHAINLIT_URL`.

---

### 4. Missing `.claude/skills/` in Docker image

**Symptom:** After login, the app displayed: `"Skill not found: /app/.claude/skills/company_data/SKILL.md"`

**Root cause:** Two issues:
1. The `Dockerfile` did not `COPY` the `.claude/skills/` directory
2. The `.dockerignore` excluded `.claude/` entirely

**Fix in `Dockerfile`:**
```dockerfile
COPY .claude/skills/ ./.claude/skills/
```

**Fix in `.dockerignore`:**
```
.claude/
!.claude/skills/
```

The `!` prefix creates an exception — `.claude/` is excluded but `.claude/skills/` is re-included.

---

### 5. MCP wrapper scripts failing in container (no `.env` file)

**Symptom:** The MS365 email source returned: `"Email search via Microsoft Graph API is unavailable in the current setup (requires organisational/delegated permissions mode)."` The LLM was not even attempting to call the MS365 tools.

**Root cause:** `ms365-mcp-wrapper.sh` and `mssql-mcp-wrapper.sh` both contained `source "$(dirname "$0")/.env"`. In the container, `.env` is excluded by `.dockerignore`, so this `source` command failed. Even without `set -e`, the error output on stderr likely caused the MCP stdio transport to malfunction, preventing tool discovery.

**Fix in both wrapper scripts:**
```bash
# Before (breaks in container):
set -a
source "$(dirname "$0")/.env"
set +a

# After (graceful fallback):
set -a
[ -f "$(dirname "$0")/.env" ] && source "$(dirname "$0")/.env"
set +a
```

The container's environment variables (set via `az containerapp update --set-env-vars`) are inherited by child processes automatically, so the `.env` file is only needed for local development.

---

### 6. MS365 `search-query` fails in app-only (client credentials) mode

**Symptom:** Source 3 (Email Correspondence) returned: `"the MS365 MCP server is running in app-only mode, which does not have permission to search email messages (this requires --org-mode)"`

**Root cause:** The Microsoft Graph `/search/query` endpoint for `entityTypes: ["message"]` only supports **delegated** permissions (interactive user login). It does not work with **application** permissions (client credentials flow), regardless of whether `Mail.Read` application permission is granted and admin-consented. The `--org-mode` flag was already set, but org-mode uses client credentials — which the Search API rejects.

Verified with:
```bash
# List application permissions (Role grants) — Mail.Read was present
az rest --method GET \
  --url "https://graph.microsoft.com/v1.0/servicePrincipals/{sp-id}/appRoleAssignments"

# Confirmed: Mail.Read (app), MailboxSettings.Read (app), User.Read.All (app) — all admin-consented
# But /search/query for messages still returns 403
```

**Fix:** Updated the skill ([SKILL.md](.claude/skills/company_data/SKILL.md)) to use `mcp__ms365__list-mail-messages` with `$filter` or `$search` parameters instead of `search-query`. The `/users/{id}/messages` endpoint supports application permissions.

**Skill change (quick reference):**
```
# Before:
Use mcp__ms365__search-query with: {"search": "@acme.com received>=2024-03-09", ...}

# After:
Use mcp__ms365__list-mail-messages with:
  $filter=contains(from/emailAddress/address,'@acme.com') and receivedDateTime ge 2024-03-09
  $top=50, $orderby=receivedDateTime desc
```

---

### 7. Streaming text duplication (stuttered/doubled words)

**Symptom:** The UI rendered every text token twice, producing garbled output like:
```
TheThe MS MS365365 search search query requires query requires a a region parameter region parameter.
```
and:
```
NowNow let let me run me run all all four four sources sources in in parallel parallel
```

**Root cause:** The `include_partial_messages=True` option was passed to the Agent SDK's `run()` method. This causes the SDK to yield **partial** (cumulative) message events in addition to the normal delta events. The Chainlit streaming handler was treating every event as a delta (appending new text), but partial messages contain the *full text so far* — so each token was effectively rendered twice: once from the partial event, once from the delta.

**Fix in `src/app.py`:**
```python
# Before (causes double rendering):
options_kwargs = dict(
    ...
    include_partial_messages=True,
)

# After (only delta events, no duplication):
options_kwargs = dict(
    ...
    # include_partial_messages removed
)
```

**Lesson:** `include_partial_messages=True` is useful if you need to replace the entire message content on each event (e.g., re-rendering a full Markdown block). If you're streaming by appending deltas (as Chainlit's `cl.Message.stream_token()` does), leave it off — otherwise every token arrives twice.

---

### 8. Disabled MCP tool must be removed from ALLOWED_TOOLS too

**Symptom:** Even after adding `search-query` to `disabledTools` in `.mcp.json`, the model still attempted to call `mcp__ms365__search-query`, resulting in error messages:
```
[chatbot] mcp__ms365__search-query returned an error — proceeding with available data.
```

**Root cause:** The `ALLOWED_TOOLS` list in `src/agents/mcp_config.py` still contained `"mcp__ms365__search-query"`. The Agent SDK uses this list to tell the model which tools are available. Even though the MCP server had the tool disabled (so calls would fail), the model still saw it as an option and tried to use it.

**Fix:** Remove the tool from both places:
1. `.mcp.json` — add to `disabledTools` (prevents MCP server from exposing it)
2. `src/agents/mcp_config.py` — remove from `ALLOWED_TOOLS` (prevents model from seeing it)

**Lesson:** Tool availability has two gates: the MCP server (which tools exist) and the agent's allowed-tools list (which tools the model is told about). Both must agree. Disabling a tool on only one side leads to either phantom tool calls (model tries, server rejects) or silent tool exposure (server offers, model ignores because it's not in the allow-list).

---

### 9. EODHD API returns 402 on free plan for search and parallel calls

**Symptom:** Multiple EODHD tool calls returned errors, and the model reported:
```
The EODHD API is returning 402 errors, which appears to block the parallel calls.
The EODHD search endpoint requires a paid plan.
```

**Root cause:** The EODHD free/demo API key only supports a subset of endpoints. The `/api/search/{query}` endpoint (used by `mcp__eodhd__get_stocks_from_search`) and several data endpoints require a paid plan. Parallel calls hitting rate limits or plan limits compound the issue.

**Impact:** The model gracefully degraded — it reported the 402 errors to the user and continued with the remaining three data sources (WebSearch, MS365, MSSQL). No code fix needed, but the skill prompt should note which EODHD features require paid plans.

---

### 10. Chainlit Steps showing generic "Used tool result" for all tools

**Symptom:** All `cl.Step` instances in the Chainlit UI rendered as "Used tool result" regardless of the name passed to the constructor. This affected thinking steps, tool call steps, and tool result steps identically.

**Root cause:** Two compounding issues:

1. **The Agent SDK's `query()` does NOT yield `StreamEvent` for intermediate tool_use blocks.** Tool calls are handled internally by the SDK. The `StreamEvent` content_block_start/delta/stop events only fire for the *final* assistant response (the text/thinking that gets streamed to the user). Intermediate tool calls and results are yielded as `AssistantMessage` and `UserMessage` objects instead.

2. **Tool name was being looked up from `tool_names` dict, which was never populated.** The code expected `StreamEvent` content_block_start with `type=tool_use` to populate `tool_names[tool_use_id] = tool_name`. Since these events never fired for intermediate turns, `tool_names` stayed empty, and every tool result fell through to the fallback name `"tool"`, producing `f"tool result"` → displayed as "Used tool result".

**The SDK message flow is:**
```
SystemMessage          → system prompt
AssistantMessage       → thinking + tool_use blocks (contains ToolUseBlock with id & name)
UserMessage            → ToolSearch result (matches key in tool_use_result) — skip
UserMessage            → "Tool loaded." confirmation — skip
AssistantMessage       → next tool_use blocks
UserMessage            → actual tool data (ToolResultBlock with tool_use_id)
AssistantMessage       → final response (streamed via StreamEvent)
ResultMessage          → session_id
```

**Fix in `src/app.py`:**
```python
# 1. Handle AssistantMessage to extract tool names from ToolUseBlock
if isinstance(sdk_msg, AssistantMessage):
    for block in sdk_msg.content:
        if isinstance(block, ToolUseBlock):
            if block.name == "ToolSearch":
                continue  # skip SDK internals
            tool_names[block.id] = block.name
            # Create "call" step here
            ...
    continue

# 2. In UserMessage handler, skip SDK-internal messages
tur = sdk_msg.tool_use_result
if isinstance(tur, dict) and "matches" in tur:
    continue  # ToolSearch result
# Skip "Tool loaded." confirmations
...
# 3. Look up tool name from tool_names[tool_use_id]
rname = tool_names.get(tool_id, "tool")
```

**Key imports added:**
```python
from claude_agent_sdk import AssistantMessage
from claude_agent_sdk.types import TextBlock, ToolUseBlock
```

**Lesson:** The Agent SDK yields `AssistantMessage` objects (not `StreamEvent`) for intermediate tool calls. To get tool names, parse `ToolUseBlock` entries from `AssistantMessage.content` and map `block.id → block.name`. Also filter out SDK-internal messages: ToolSearch results (have `"matches"` in `tool_use_result`), "Tool loaded." confirmations (`TextBlock` with that exact text), and ToolSearch tool_use blocks (name `"ToolSearch"`).

---

### 11. Container killed with exit code -9 (SIGKILL) under multi-user load

**Date:** 2026-03-11

**Symptom:** With 3 concurrent users, the container intermittently crashed with "Command failed with exit code -9 (exit code: -9)". System logs showed repeated `Probe of StartUp failed with status code: 1` warnings.

**Root cause:** Two compounding issues:
1. **No startup probe configured.** Azure's default probe was too aggressive — it killed the container before Chainlit finished initializing.
2. **Insufficient memory.** `customerdemo1` had only 1 CPU / 2Gi, which was too little for 3 users each running a persistent `claude` subprocess + MCP server processes (15-20+ processes total).

**Fix:**
```bash
# Configure health probes via YAML (must include ALL env vars — see issue 12)
# Startup probe: 5s delay, 10s period, 12 failures = ~125s to boot
# Liveness probe: 30s period, 3 failures = 90s before restart
# Readiness probe: 10s period, 3 failures = 30s before traffic pause

# Increase resources
# cpu: 2.0, memory: 4Gi (minimum for multi-user)

# Enable sticky sessions for Socket.IO
az containerapp ingress sticky-sessions set \
  --name "$CONTAINER_APP_NAME" \
  --resource-group "$RESOURCE_GROUP" \
  --affinity sticky

# Configure scaling: max 2 concurrent users per replica
az containerapp update \
  --name "$CONTAINER_APP_NAME" \
  --resource-group "$RESOURCE_GROUP" \
  --min-replicas 1 --max-replicas 5 \
  --scale-rule-name http-rule \
  --scale-rule-type http \
  --scale-rule-http-concurrency 2 \
  --revision-suffix "scale$(date +%s)"
```

---

### 12. YAML update wiped all environment variables — app crashed with exit code 1

**Date:** 2026-03-11

**Symptom:** After applying probe configuration via `az containerapp update --yaml`, the new revision failed immediately with exit code 1. Console logs showed: `Missing or empty auth env vars: AUTH_MICROSOFT_ENTRA_ID_TENANT_ID, AUTH_MICROSOFT_ENTRA_ID_ID, AUTH_MICROSOFT_ENTRA_ID_SECRET`. The site was completely down because Single revision mode routed 100% traffic to the failed revision.

**Root cause:** The `--yaml` flag **replaces** the entire container spec — it does not merge. The YAML only contained `resources` and `probes` but not `env`, so all environment variables were wiped.

**Fix:** Retrieve env vars from the last working revision, then redeploy with a complete YAML:
```bash
# 1. Get env vars from the working revision
az containerapp revision show \
  --name customerdemo \
  --resource-group customerdemo-rg \
  --revision <working-revision-name> \
  --query "properties.template.containers[0].env" -o json

# 2. Create YAML with env + resources + probes (all three)
# 3. Redeploy
az containerapp update \
  --name customerdemo \
  --resource-group customerdemo-rg \
  --yaml complete-config.yaml \
  --revision-suffix "fix$(date +%s)"
```

**Lesson:** Always include `env`, `resources`, and `probes` in YAML updates. The `--set-env-vars` CLI flag is additive, but `--yaml` is a full replacement.

---

### 13. "Could not reach the server" — Socket.IO session mismatch after restart

**Date:** 2026-03-11

**Symptom:** After fixing the env var issue (issue 12), both container apps showed as "Running" but users saw "Could not reach the server" in the Chainlit UI. Console logs showed: `Invalid session sFoMcQT1-z6LudWgAAAA`.

**Root cause:** Two issues:
1. **Stale browser sessions.** The container restart destroyed all in-memory Socket.IO sessions. Browsers still held old session IDs, which the new container rejected.
2. **Missing sticky sessions.** With multiple replicas and no session affinity, the initial HTTP request might hit replica A, but the WebSocket upgrade could hit replica B — which has no knowledge of that session.

**Fix:**
1. Enable sticky sessions: `az containerapp ingress sticky-sessions set --affinity sticky`
2. Users must hard-refresh (`Ctrl+Shift+R`) or use incognito after a container restart.

---

## Lessons Learned

### Docker / Container

1. **Always test with `docker run` locally** before pushing to ACR. Running `docker run --rm <image> ls /path/` can quickly verify files are included.
2. **`useradd --system` does not create a home directory.** Always use `--create-home` if the app user needs a writable home (for caches, configs, etc.).
3. **`.dockerignore` negation patterns (`!`) must come after the exclusion.** Order matters: exclude first, then re-include specific subdirectories.

### Azure Container Apps

4. **Same image tag = no new revision.** Azure may skip revision creation if the image reference is identical. Always use `--revision-suffix` with a unique value when redeploying.
5. **ACR login tokens expire.** If `docker push` fails with `unauthorized`, re-authenticate with `az acr login --name <registry>`.
6. **Use `az acr build` for cloud-native builds** to avoid local push auth issues entirely.

### Chainlit / OAuth

7. **`CHAINLIT_URL` is the correct env var** for controlling the user-facing URL (and OAuth redirect URIs) when behind a reverse proxy. Not `AUTH_URL`.
8. **Always check the actual redirect URI in the browser URL bar** when debugging OAuth errors — it shows exactly what the app sent.

### MCP / Subprocess Scripts

11. **Wrapper scripts must handle missing `.env` gracefully.** In containers, env vars are injected directly — `.env` files don't exist. Use `[ -f .env ] && source .env` instead of unconditional `source .env`.
12. **Container env vars propagate to child processes automatically.** MCP servers spawned by Claude Code CLI inherit all env vars from the Chainlit parent process. No special plumbing needed.

### Microsoft Graph API Permissions

13. **`/search/query` for messages is delegated-only.** The Microsoft Search API (`/search/query` with `entityTypes: ["message"]`) does **not** support application permissions. It only works with delegated (user-interactive) auth flows. In app-only / client-credentials mode (e.g., `--org-mode` with `MS365_MCP_CLIENT_SECRET`), calling `search-query` for mail will fail with a permissions error — even if `Mail.Read` application permission is granted and admin-consented.
14. **Use `list-mail-messages` with `$filter` as the app-only alternative.** The `/users/{id}/messages` endpoint supports application permissions. Use OData `$filter` (e.g., `contains(from/emailAddress/address,'@domain.com')`) or KQL `$search` (e.g., `"from:user@domain.com"`) to replicate search functionality.
15. **Verify both permission types separately.** An app registration can have both delegated (`Scope`) and application (`Role`) permissions for the same API. Working locally (interactive login = delegated) does not guarantee it works in a container (client credentials = application). Always check with: `az rest --method GET --url "https://graph.microsoft.com/v1.0/servicePrincipals/{sp-id}/appRoleAssignments"` to confirm which application permissions have admin consent.

### Streaming / Chainlit UI

16. **`include_partial_messages=True` causes double-rendered text when using `stream_token()`.** Partial messages contain the full cumulative text; if the handler appends them as deltas, every token appears twice. Only enable partial messages if your UI replaces (not appends) the message content on each event.
17. **Disabling a tool requires two changes: MCP `disabledTools` AND `ALLOWED_TOOLS`.** Removing from only one side causes phantom tool calls (model tries → server rejects) or leaves the tool silently available. Always update both the MCP server config and the agent's tool allow-list in sync.

### Claude Agent SDK Message Types

19. **`AssistantMessage` (not `StreamEvent`) carries intermediate tool_use blocks.** The Agent SDK handles tool execution internally. `StreamEvent` only fires for the final streamed response. To get tool names for intermediate calls, parse `ToolUseBlock` entries from `AssistantMessage.content` and build a `tool_use_id → tool_name` mapping.
20. **Filter out SDK-internal messages.** The SDK yields three `UserMessage` types per tool call: ToolSearch result (`"matches"` in `tool_use_result`), "Tool loaded." confirmation (`TextBlock`), and actual data. Only the third should be shown to users.
21. **Loading one MCP tool loads ALL tools from that MCP server.** After the first ToolSearch resolves a tool from an MCP server, subsequent tools from the same server are available immediately — no new ToolSearch fires. Tool names must come from `AssistantMessage.ToolUseBlock`, not from ToolSearch.

### EODHD API

18. **EODHD free/demo keys return 402 for many endpoints.** The search endpoint (`/api/search/`), fundamentals, technicals, and screener all require paid plans. The skill prompt should document which tools need paid access so the model can skip them and fall back to alternatives (e.g., direct ticker lookup instead of search).

### Agent SDK Session Management

22. **Use `ClaudeSDKClient` instead of `query()` for persistent sessions.** The `query()` function spawns a new `claude` subprocess on every call, meaning MCP servers reconnect on every user message. `ClaudeSDKClient` keeps a single subprocess alive: `connect()` in `on_chat_start`, `client.query()` + `client.receive_response()` per message, `disconnect()` in `on_chat_end`. This eliminates per-prompt MCP reconnection overhead.
23. **`ClaudeSDKClient` removes the need for `resume=` session tracking.** The persistent subprocess maintains its own conversation history. `AgentSession.sdk_session_id` and the `resume=` option on `ClaudeAgentOptions` are no longer needed.
24. **`on_chat_end` is essential for cleanup.** Without it, the `claude` subprocess and its MCP server connections leak when the browser tab closes. Always `await client.disconnect()` in `@cl.on_chat_end`.

### Health Probes and Scaling

25. **Configure startup probes to prevent premature kills.** Without a startup probe (or with tight defaults), Azure kills the container with SIGKILL (exit code -9) before Chainlit finishes initializing. Set `failureThreshold: 12` with `periodSeconds: 10` for ~125s grace period.
26. **Exit code -9 = SIGKILL = OOM or probe timeout.** When a container is killed with exit code -9, check both: (a) system logs for `ProbeFailed` messages, and (b) memory usage. With 3 concurrent users running persistent subprocesses, 2Gi is insufficient — use 4Gi minimum.
27. **`az containerapp update --yaml` replaces the entire container spec.** The YAML is not merged — it overwrites. If you omit `env` from the YAML, all environment variables are wiped. Always retrieve current env vars first with `az containerapp revision show ... --query "properties.template.containers[0].env"` and include them in the YAML.
28. **In Single revision mode, a failed revision takes down the site.** Azure routes 100% traffic to the latest revision even if it fails. There is no automatic rollback. Check with `az containerapp revision list ... -o table` — if the latest revision shows `Failed` with `100` traffic weight, redeploy a fixed revision.
29. **Enable sticky sessions for Socket.IO / WebSocket apps.** Chainlit uses Socket.IO which stores session state in memory. Without sticky sessions (`--affinity sticky`), requests from the same user may hit different replicas, causing "Could not reach the server" errors. The `Invalid session` error in logs confirms this.
30. **"Could not reach the server" after a restart is usually a stale browser session.** When the container restarts, all in-memory Socket.IO sessions are lost. The browser still holds the old session ID, causing the server to reject it. Fix: hard-refresh (`Ctrl+Shift+R`) or open an incognito window.
31. **Use `--scale-rule-http-concurrency 2` for heavy per-user workloads.** Each user session spawns 15-20+ subprocesses (claude subprocess + MCP servers). Low concurrency per replica prevents memory exhaustion and ensures responsive scaling.

### .env Files

9. **Unquoted special characters in `.env` break `source`-based loading.** Characters like `~` in values (e.g., `SECRET=abc~def`) can be interpreted by bash as home directory expansion. Always quote values containing special characters.
10. **Bash `source .env` stops processing after encountering a parse error.** Variables defined after the broken line will silently fail to load — no error is shown.
