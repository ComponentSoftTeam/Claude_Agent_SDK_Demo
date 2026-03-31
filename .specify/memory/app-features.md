# Customer Deep Research Agent — App Features & Project Context

> This file is the authoritative reference for what this specific application does,
> its architecture, data sources, and implementation details.
> The project constitution (constitution.md) governs HOW we build it;
> this file governs WHAT we are building.

---

## Application Overview

The **Customer Deep Research Agent** automatically researches a business customer by
aggregating and analyzing public company data, internal email correspondence, and
ERP/CRM order history, then produces a structured research report — delivered as
Markdown, Word (DOCX), PDF, and a PowerPoint slide deck — that helps sales and
account teams prepare for meetings, negotiations, or account reviews.

### Problem Statement

Account teams spend significant time manually digging through inboxes, CRM notes,
and chat logs before important customer meetings. This tool automates that process
using AI-powered multi-agent orchestration.

### Core User Journey

1. User provides a customer name and/or email address(es).
2. A **Company Research Subagent** fetches publicly available data about the company
   (news, historical stock prices, last yearly and quarterly report digest, investor
   relations web page, etc.) using the EODHD MCP tools and web fetching
   (`company_data` skill) and writes a summary to
   `output/<customer>/company_research.md`.
3. An **Email Research Subagent** searches all emails sent to and received from the
   customer's email domain via MS365 MCP tools and writes a summary to
   `output/<customer>/email_summary.md`.
4. A **CRM/ERP Subagent** queries the internal MSSQL database for all orders placed
   by the customer in the last 12 months and writes a summary to
   `output/<customer>/crm_summary.md`.
5. A **Research Synthesis Subagent** (Opus model) reads all three summaries and
   produces a structured research report in Markdown format at
   `output/<customer>/research_report.md`.
6. A **Document Export Subagent** converts the report to (all optional, user chooses):
   - `output/<customer>/research_report.pdf` (PDF, via `pdf` skill)
   - `output/<customer>/research_report.docx` (Word document, via `docx` skill)
   - `output/<customer>/research_deck.pptx` (8–10 slide deck with key findings,
     via `pptx` skill)
   - `output/<customer>/research_data.xlsx` (spreadsheet, via `xlsx` skill)

---

## Technology Stack

| Concern            | Mandated Tool / Version               |
|--------------------|---------------------------------------|
| Language           | Python 3.12                           |
| Package manager    | uv                                    |
| AI agent framework | `claude-agent-sdk`                    |
| Test runner        | pytest + pytest-asyncio               |
| Agent testing      | pytest-claude-agent-sdk               |
| Validation         | Pydantic v2                           |
| Linting            | Ruff                                  |
| Formatting         | Black                                 |
| Chat UI            | Chainlit (multi-user, multi-session, WebSocket streaming, Docker-friendly) |
| Email / M365 data  | `ms365_mail.py` script (Microsoft Graph API, client credentials) |
| AI models          | Claude (Anthropic) via `anthropic` SDK |

---

## Chat Interface

The application exposes a **Chainlit**-based web UI as its primary interface.

- **Why Chainlit**: purpose-built for LLM chat apps; built-in per-tab session isolation
  (multi-user, multi-session out of the box); WebSocket streaming; auth support
  (OAuth, password, API key); single Docker container deployment.
- **Entry point**: `src/app.py` — a Chainlit app that accepts a customer name/email
  from the user and triggers the Lead Agent, streaming progress updates back to the UI.
- **Authentication**: Microsoft Entra ID (Azure AD) via Chainlit's built-in OAuth
  provider. All users from the configured tenant are authorized (no RBAC). Auth is
  configured in `src/auth/config.py` which maps `AUTH_MICROSOFT_ENTRA_ID_*` env vars
  to Chainlit's `OAUTH_AZURE_AD_*` env vars at startup. The `@cl.oauth_callback` in
  `src/app.py` accepts all authenticated Azure AD users. The Entra app registration
  is named "CustomerDeepResearchDemo" (single tenant). Sign-out clears the local
  Chainlit session only (no Entra-side SLO).
- **Session model**: each browser tab gets an isolated Chainlit session; no shared
  mutable state between users. Authenticated sessions persist across page refreshes
  (session timeout: 3600s; user session expiry: 15 days).
- **Deployment**: `chainlit run src/app.py --host 0.0.0.0 --port 8000` inside a
  single Docker container (no separate frontend container needed).

---

## Agent Architecture

### Pattern: Multi-Agent Orchestration (Lead + Specialists)

```
User request (customer name / email)
    └── Lead Agent (tools: [Task])
            ├── Company Research Subagent  (tools: [EODHD MCP tools, Write])
            ├── Email Research Subagent    (tools: [ms365_mail.py via Bash — read-only, Write])
            ├── CRM/ERP Subagent           (tools: [MSSQL MCP tools — read-only, Write])
            ├── Research Synthesis Subagent (tools: [Read, Write])
            └── Document Export Subagent   (tools: [Read, Write, docx/pdf/pptx skills])
```

- The **Lead Agent** receives the customer identifier and decomposes the research
  task into parallel subtasks (steps 2–4 run in parallel; steps 5–6 are sequential).
- The **Company Research Subagent** fetches public company data via EODHD MCP tools
  (news, stock prices, fundamentals) and writes `company_research.md`.
- The **Email Research Subagent** searches the target user's mailbox via
  `ms365_mail.py` script (run via Bash, using Microsoft Graph API with client
  credentials auth), then writes `email_summary.md`.
- The **CRM/ERP Subagent** queries the MSSQL database for orders in the last 12
  months and writes `crm_summary.md`.
- The **Research Synthesis Subagent** (Opus model) reads all three summaries and
  writes the final structured research report `research_report.md`.
- The **Document Export Subagent** asks the user which formats to export and
  generates them one at a time: PDF, DOCX, PPTX slide deck (8–10 slides),
  and/or XLSX spreadsheet (all optional).

### Model Assignment by Subagent

| Subagent                    | Model                        | Rationale                         |
|-----------------------------|------------------------------|-----------------------------------|
| Lead Agent                  | claude-sonnet-4-6            | Orchestration; moderate reasoning |
| Company Research Subagent   | claude-haiku-4-5-20251001    | Simple tool calls; cost-sensitive |
| Email Research Subagent     | claude-haiku-4-5-20251001    | Simple tool calls; cost-sensitive |
| CRM/ERP Subagent            | claude-haiku-4-5-20251001    | Simple SQL + formatting           |
| Research Synthesis Subagent | claude-opus-4-6              | Deep analysis; quality-critical   |
| Document Export Subagent    | claude-sonnet-4-6            | Format conversion; moderate task  |

---

## Data Sources

### Source 1: Public Company Data (via EODHD MCP Server + Web)

- **MCP server**: EODHD (`mcp__eodhd__*` tools), accessed via `company_data` skill
- **Data fetched**:
  - Company news (`get_company_news`)
  - Historical stock prices (`get_historical_stock_prices`)
  - Fundamentals including annual and quarterly reports (`get_fundamentals_data`)
  - Earnings trends (`get_earnings_trends`)
- **Investor Relations page**: The agent also fetches and scrapes the company's
  public investor relations website (e.g. `https://<company>.com/investor-relations`)
  to extract the latest press releases, earnings call transcripts, guidance, and
  management commentary. This will be incorporated into the `company_data` skill.
- **Output**: `output/<customer>/company_research.md`

### Source 2: Microsoft 365 Email (via ms365_mail.py script)

- **Script**: `.claude/skills/company_data/scripts/ms365_mail.py` (run via Bash)
- **Auth**: Client credentials (app-only) flow using `msal` library — no interactive login needed
- **Filter strategy**: KQL `$search` with `from:` / `to:` domain matching
  (e.g., `"(from:nokia.com OR to:nokia.com) received>=2024-03-09"`)
- **Fields extracted per message** (default `--select`):
  `id`, `subject`, `from`, `toRecipients`, `receivedDateTime`
- **Subcommands**: `verify` (test auth), `search` (KQL query), `get` (single message by ID)
- **Credentials** loaded from `.env`:
  - `MS365_MCP_TENANT_ID`
  - `MS365_MCP_CLIENT_ID`
  - `MS365_MCP_CLIENT_SECRET`
  - `MS365_MCP_TARGET_USER` (mailbox UPN to search)
- **Output**: `output/<customer>/email_summary.md`

### Source 3: ERP/CRM Orders (via MSSQL MCP Server)

- **MCP server**: MSSQL (`mcp__mssql__*` tools)
- **Query scope**: All orders placed by the customer in the last 12 months
- **Output**: `output/<customer>/crm_summary.md`

### Future Data Sources (planned)

- Microsoft Teams chat history (via Graph API)
- Calendar meeting history (via Graph API)
- OneNote / SharePoint notes (via Graph API)

---

## Key Features

### Feature 001 — Email Correspondence Fetch & Summary

Fetch all email correspondence between the logged-in user and a specified customer's
email domain, across all known email addresses for that customer. Deduplicate by
message ID, sort chronologically, and write a business-focused summary.

**Inputs**: Customer email address(es) / domain, user account
**Outputs**: `email_summary.md` — covering key topics, relationship nature,
milestones, recurring patterns, open items

### Feature 002 — Public Company Research

Fetch and summarize publicly available financial and news data for the customer's
company using EODHD MCP tools, supplemented by the company's investor relations
web page (press releases, earnings transcripts, management guidance).

**Inputs**: Company name / ticker symbol, investor relations URL (optional)
**Outputs**: `company_research.md` — covering recent news, stock performance,
annual/quarterly financial highlights, earnings trends, and IR page highlights

### Feature 003 — CRM/ERP Order History

Query the internal MSSQL database for all orders placed by the customer in the
last 12 months and produce a structured summary.

**Inputs**: Customer identifier (name / account ID)
**Outputs**: `crm_summary.md` — covering order volume, revenue, product mix,
notable trends or anomalies

### Feature 004 — Research Synthesis Report

Synthesize all three data source summaries into a single, structured research
report in Markdown format.

**Inputs**: `company_research.md`, `email_summary.md`, `crm_summary.md`
**Outputs**: `research_report.md` — structured Markdown with sections for company
overview, relationship health, commercial history, key risks and opportunities,
and recommended talking points
**Model**: `claude-opus-4-6`

### Feature 005 — Report File Export (PDF + DOCX + PPTX + XLSX) ✅ IMPLEMENTED

On-screen report display is mandatory; all file exports are optional — user chooses which formats to generate.
Generation logic lives in the `company_data` skill (Steps 5–10), not in app code.
App.py detects generated `.pdf`, `.docx`, `.pptx`, and `.xlsx` files via `_detect_file_path()` /
`_detect_file_paths_in_text()` and serves them as `cl.File` download links.

**Step 5 (mandatory)**: Display full report on screen + save as Markdown to `/tmp/reports/<session_id>/`.
**Step 6**: Agent asks user which export formats they want (PDF, DOCX, PPTX, XLSX).
**Step 7 — PDF (optional)**: Markdown → HTML (`markdown` lib) → PDF (`weasyprint`).
**Step 8 — DOCX (optional)**: Generates via `docx` npm package (docx-js) Node.js script. Professional Word document with styled headings, tables, and TOC.
**Step 9 — PPTX (optional)**: Generates via PptxGenJS Node.js script. 9–14 slides covering all 4 sources.
**Step 10 — XLSX (optional)**: Generates via the `xlsx` agent skill.
**CRITICAL**: All exports generated **one at a time, sequentially** (never in parallel) — parallel generation overloads memory. Each file must complete and display its download icon before the next starts.
**Output location**: `/tmp/reports/<session_id>/` (ephemeral)
**Dependencies**: `weasyprint>=62.0`, `markdown>=3.6` (Python); `pandoc` (apt); `pptxgenjs`, `docx` (Node.js global install in Docker)
**Skills loaded**: `company_data`, `country_info`, `pdf`, `pptx`, `docx` in `SKILLS` list (`src/app.py`)

### Feature 006 — Microsoft Entra Authentication

Require Microsoft Entra ID (Azure AD) sign-in before granting access to the chatbot.
Uses Chainlit's built-in Azure AD OAuth provider. All users from the configured
single-tenant organization are authorized (no role-based restrictions).

**Configuration**: `AUTH_MICROSOFT_ENTRA_ID_TENANT_ID`, `AUTH_MICROSOFT_ENTRA_ID_ID`,
`AUTH_MICROSOFT_ENTRA_ID_SECRET` env vars mapped to Chainlit's `OAUTH_AZURE_AD_*`
at startup via `src/auth/config.py`.
**Entra app registration**: "CustomerDeepResearchDemo" (single tenant)
**Callback URL**: `{APP_URL}/auth/oauth/azure-ad/callback`
**Spec**: `specs/004-entra-auth/spec.md`

### Feature 007 — Real-Time Streaming UI with Tool Visibility

Stream agent progress to the Chainlit UI in real time. Each agent turn renders
collapsible `cl.Step` elements for thinking, tool calls, and tool results, nested
under an invisible parent message. The final answer streams token-by-token into a
separate `cl.Message` below the steps.

**Key behaviors**:
- **Thinking steps**: Extended-thinking deltas stream into a "Thinking…" step
  (type `llm`), finalized on `content_block_stop`.
- **Tool call steps**: Created from `AssistantMessage` `ToolUseBlock` entries for
  intermediate turns, and from `StreamEvent` `content_block_start` for the final
  turn. Step name uses prettified MCP tool names (e.g., "eodhd > get_live_price_data call").
- **Tool result steps**: Created from `UserMessage` tool results. Shows truncated
  output (≤500 chars) or error message. SDK-internal messages (ToolSearch results,
  "Tool loaded." confirmations) are filtered out.
- **Answer streaming**: `text_delta` events stream into a lazily-created `cl.Message`.
  If tool calls preceded the text, a fresh message is created so the answer appears
  below the step timeline.
- **Prettified tool names**: `_prettify_tool_name()` converts `mcp__server__tool`
  to `server > tool` for display.

**Implementation**: `src/app.py` `on_message()` handler, iterating `client.receive_response()`.

### Feature 008 — Persistent Agent SDK Session (Multi-Turn Conversations)

Maintain conversation context across multiple user messages within a single
Chainlit tab using a **persistent `ClaudeSDKClient`**. The bundled `claude`
subprocess starts once in `on_chat_start` and stays alive for all messages in
the session, avoiding per-prompt MCP server reconnection overhead. The subprocess
maintains its own conversation history internally — no `resume=` needed.

**Session lifecycle**:
- `on_chat_start`: Create `ClaudeSDKClient(options)`, call `await client.connect()`,
  store in `cl.user_session["sdk_client"]`. Subprocess + MCP servers start here.
- `on_message`: `await client.query(prompt)` sends to existing subprocess;
  `client.receive_response()` yields messages until `ResultMessage`.
- `on_chat_end`: `await client.disconnect()` stops the subprocess and cleans up
  MCP connections when the browser tab closes.
- Scoped to a single browser tab (Chainlit session isolation).

**Implementation**: `src/app.py` `on_chat_start()`, `on_message()`, `on_chat_end()`.
`AgentSession` model is no longer used (subprocess maintains state internally).

### Feature 009 — Read-Only MCP Tool Allowlist

Restrict the agent to a curated, read-only subset of MCP tools. The `ALLOWED_TOOLS`
list in `src/agents/mcp_config.py` is the single source of truth for which tools the
model may call. Tools are grouped by MCP server (eodhd, mssql) plus built-in
tools (`WebSearch`, `WebFetch`, `Bash`, etc.). MS365 email is handled by
`ms365_mail.py` via Bash (not MCP). Dangerous write/delete tools are excluded by
both the allowlist and the MCP server's `disabledTools` config in `.mcp.json`.

**Dual gating**: A tool must be (a) not in `disabledTools` in `.mcp.json` AND
(b) listed in `ALLOWED_TOOLS` to be usable. Removing from only one side causes
phantom calls or silent exposure.

**Implementation**: `src/agents/mcp_config.py` `ALLOWED_TOOLS`;
`.mcp.json` `disabledTools` per server.

### Feature 010 — Input Validation & Error Handling

Validate user input and handle agent errors gracefully with user-friendly messages.

**Input validation** (`validate_message()`):
- Empty/whitespace-only messages are silently ignored.
- Messages ≥4,000 characters trigger a warning note appended after the response.

**Error handling** (try/except in `on_message()`):
- `asyncio.TimeoutError` (300s) → `ERROR_TIMEOUT` message.
- `anthropic.APIStatusError` / `APIConnectionError` → `ERROR_SERVICE_UNAVAILABLE`.
- Unhandled exceptions → `ERROR_GENERIC` + stderr traceback + logging.
- Errors are reported to the user; the persistent client remains connected.
- Empty final answer (no streamed text and no `ResultMessage.result`) →
  `ERROR_MALFORMED_RESPONSE`.

**Implementation**: `src/app.py` `validate_message()` and error handlers.

### Feature 011 — Skill-Based System Prompt Composition

Build the agent's system prompt dynamically by combining a base prompt with one or
more skill files. Skills are Markdown files (`SKILL.md`) under `.claude/skills/<name>/`
that provide domain-specific instructions and tool usage guidance.

**Current skills**:
- `company_data` — guides the agent on fetching and analyzing company financial data from EODHD, MS365 email, MSSQL, and web sources.
- `country_info` — fetches key country-level statistics (area, population, GDP, GDP in PPP, GDP per capita) using Eurostat (EU/EFTA/candidate countries) or World Bank (all other countries) scripts.
- `pdf` — PDF creation, manipulation, and extraction.
- `pptx` — PowerPoint slide deck creation and editing.
- `docx` — Word document creation and editing.

**Implementation**: `src/prompts/__init__.py` `build_full_system_prompt()`;
skill files in `.claude/skills/`.

### Feature 012 — Containerized Deployment (Azure Container Apps)

Deploy the application as a single Docker container to Azure Container Apps.
The image contains Python 3.12 (Chainlit + eodhd MCP + ms365_mail.py),
Node.js 22 (mssql MCP server), and uv for dependency management.

**Key design decisions**:
- All secrets injected as runtime env vars (never baked into the image).
- MCP wrapper script (`mssql-mcp-wrapper.sh`) gracefully handles missing `.env`
  files in containers (`[ -f .env ] && source .env`). MS365 email uses
  `ms365_mail.py` which loads `.env` internally.
- Non-root `appuser` with explicit home directory for uv cache.
- `CHAINLIT_URL` env var controls OAuth redirect URI behind HTTPS reverse proxy.
- `--revision-suffix` required when redeploying with the same image tag.

**Registry**: `customerdemoacr.azurecr.io`
**App**: `customerdemo` in `customerdemo-rg` (uksouth)
**Build**: `az acr build --registry customerdemoacr --image customerdemo:latest .`
**Update**: `az containerapp update --name customerdemo --resource-group customerdemo-rg --image customerdemoacr.azurecr.io/customerdemo:latest --revision-suffix "fix$(date +%s)"`
**Implementation**: `Dockerfile`, `.dockerignore`,
`docs/azure-container-deployment_bash.md`.

### Local Development

- **Start**: `unset CLAUDECODE && export CHAINLIT_URL=http://localhost:8000 && uv run chainlit run src/app.py --host 0.0.0.0 --port 8000`
- **Must unset `CLAUDECODE`** env var (set when running inside Claude Code) — otherwise Agent SDK subprocess fails with "cannot launch inside another session".
- **Must set `CHAINLIT_URL=http://localhost:8000`** — otherwise OAuth redirects to the production URL from `.env`.

---

## Project Structure

```
specs/                    # Spec documents (NNN-feature-name/spec.md)
src/
  app.py                  # Chainlit entry point (chat UI + agent trigger + OAuth callback)
  auth/                   # Authentication configuration (env var mapping + validation)
  agents/                 # AgentDefinition factories and lead agent setup
  prompts/                # Prompt templates (plain text or Jinja2)
  models/                 # Pydantic models for inputs/outputs
output/
  <customer>/             # Per-customer output directory
    company_research.md   # Output of Company Research Subagent
    email_summary.md      # Output of Email Research Subagent
    crm_summary.md        # Output of CRM/ERP Subagent
    research_report.md    # Output of Research Synthesis Subagent
    research_report.docx  # Output of Document Export Subagent
    research_report.pdf   # Output of Document Export Subagent
    research_deck.pptx    # Output of Document Export Subagent
tests/
  unit/                   # test_NNN_feature_name.py
  integration/            # test_NNN_feature_name.py
docs/                     # Deployment docs, debugging log, architecture notes
pyproject.toml            # uv-managed project config
Principles.md             # Development principles (mirrors constitution)
CLAUDE.md                 # Claude Code agent instructions
.specify/memory/          # Persistent agent memory (constitution + this file)
.specify/templates/       # Spec/plan/tasks templates
```

---

## Domain Glossary

| Term                 | Definition                                                                         |
|----------------------|------------------------------------------------------------------------------------|
| Customer             | A business contact or organization the user has correspondence with                |
| Correspondence       | All emails exchanged between the user and the customer                             |
| Research Report      | The structured AI-generated summary output of the agent system (`research_report.md`) |
| Lead Agent           | The orchestrating agent that decomposes tasks and uses only the `Task` tool        |
| Subagent             | A specialist agent invoked by the lead agent via the `Task` tool                   |
| MCP Server           | Model Context Protocol server providing tool access (EODHD, MSSQL). MS365 email uses a direct Python script instead. |
| bodyPreview          | The first ~255 chars of an email body as returned by Graph API                     |
| EODHD                | Financial data API providing stock prices, fundamentals, and news                  |
| ERP/CRM              | Internal MSSQL database containing customer orders and account data                |
| Document Export      | Final step converting the Markdown report to DOCX, PDF, and PPTX                  |

---

## Environment & Configuration

Required environment variables (load via `.env` or shell):

| Variable                            | Purpose                                              |
|-------------------------------------|------------------------------------------------------|
| `ANTHROPIC_API_KEY`                 | Claude API authentication                            |
| `AUTH_MICROSOFT_ENTRA_ID_TENANT_ID` | Entra tenant ID (chatbot OAuth sign-in)              |
| `AUTH_MICROSOFT_ENTRA_ID_ID`        | Entra app registration client ID (chatbot OAuth)     |
| `AUTH_MICROSOFT_ENTRA_ID_SECRET`    | Entra app registration client secret (chatbot OAuth) |
| `MS365_MCP_TENANT_ID`              | Azure AD tenant ID (MCP server and m365 CLI)         |
| `MS365_MCP_CLIENT_ID`              | App registration client ID (MCP server and m365 CLI) |
| `MS365_MCP_CLIENT_SECRET`          | Client secret for app-only auth                      |
| `MS365_MCP_TARGET_USER`            | Mailbox user UPN the agent acts on behalf of         |
| `EODHD_API_KEY`                    | EODHD API key for company/market data                |
| `MSSQL_CONNECTION_STRING`          | Connection string for the ERP/CRM MSSQL database     |
| `CHAINLIT_URL`                    | Public app URL for OAuth redirect (e.g. `https://customerdemo.gentlestone-756a4b9e.uksouth.azurecontainerapps.io`; use `http://localhost:8000` locally) |

---

## Known Constraints & Limitations

- MS365 email search uses `ms365_mail.py` script (Bash, not MCP). Uses client
  credentials auth via `msal` + `requests`. KQL `$search` handles both from/to
  domain matching. The old MS365 MCP server is disabled in `.mcp.json`.
- `bodyPreview` is not returned by default; use `--select` with `bodyPreview`
  to include it, or use the `get` subcommand for full message content.
- Adaptive thinking (`"type": "adaptive"`) is used in the CLI version but may
  not be available in all deployment contexts; verify model capability before enabling.
- EODHD company data requires a valid API key and an appropriate subscription tier
  for fundamentals and earnings data.
- MSSQL queries are read-only; the subagent must not issue any INSERT/UPDATE/DELETE.
- PPTX slide deck is limited to 8–10 slides; the export subagent must prioritize
  findings accordingly.
- DOCX generation uses the `docx` npm package (docx-js); `pandoc` is installed
  in Docker for potential markdown-to-docx conversion but the primary path is
  the Node.js script approach (matching PPTX generation pattern).
- EODHD plan was upgraded — `get_fundamentals_data` and `get_bulk_fundamentals`
  are now enabled. Some endpoints (search, technicals, screener) may still return
  402 depending on subscription tier. The agent gracefully degrades and reports
  these errors.
- KQL `from:`/`to:` fields should use bare domain (`from:nokia.com`) — NOT
  `from:@nokia.com`. The `@` prefix is unnecessary and causes Chainlit display
  issues (Chainlit interprets `@word` as a mention, silently removing it).
- The `ms365_mail.py` script handles `$search` quoting internally — the KQL
  query is passed as a plain CLI argument, no manual double-quote wrapping needed.
- `StreamEvent` only fires for the final assistant turn. Intermediate tool calls
  arrive as `AssistantMessage`/`UserMessage` objects, not as stream events.
- `include_partial_messages=True` in Agent SDK causes double-rendered text when
  using Chainlit's `stream_token()` — must be left off (partial messages are
  cumulative, not deltas).
- Chainlit renders `@word` patterns as mentions in `cl.Step.output` and
  `cl.Message.content`, silently removing them from display. Wrapping content in
  markdown code fences (`` ``` ``) prevents this. Neither `\@` escaping nor
  zero-width space insertion works.
- `ALLOWED_TOOLS` in `src/agents/mcp_config.py` must include ALL tools the agent
  needs — both MCP tools and built-in Claude Code CLI tools (Glob, Bash, Write,
  Agent, Read, Grep, WebSearch, WebFetch). Missing built-in tools cause runtime
  permission errors that look like tool failures.
