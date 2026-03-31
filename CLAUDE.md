# Customer_deep_research_20260326 Development Guidelines

Auto-generated from all feature plans. Last updated: 2026-03-07

## Active Technologies
- Python 3.12 + `claude-agent-sdk`, `chainlit>=2.10.0`, `anthropic`, `pydantic>=2.0` (003-agent-sdk-mcp)
- No persistent storage — Chainlit in-memory session per tab; Agent SDK session persistence managed server-side (003-agent-sdk-mcp)
- Python 3.12 + Chainlit 2.10+ (built-in OAuth/Azure AD support), python-dotenv (env loading) (004-entra-auth)
- N/A (no persistent auth storage; Chainlit manages sessions in-memory) (004-entra-auth)
- Python 3.12 + chainlit>=2.10.0, claude-agent-sdk, weasyprint, markdown, pandoc (apt), pptxgenjs + docx (Node.js global) (005-report-file-export)
- Ephemeral `/tmp/reports/<session_id>/` — no persistent storage (005-report-file-export)

- Python 3.12 + uv (package manager), pytest, pytest-asyncio, ruff, black, (001-setup-dev-env)
- Chainlit 2.x + anthropic (Python SDK) + pydantic v2 (002-chatbot-foundation)

## Project Structure

```text
src/
tests/
```

## Commands

cd src [ONLY COMMANDS FOR ACTIVE TECHNOLOGIES][ONLY COMMANDS FOR ACTIVE TECHNOLOGIES] pytest [ONLY COMMANDS FOR ACTIVE TECHNOLOGIES][ONLY COMMANDS FOR ACTIVE TECHNOLOGIES] ruff check .

## Code Style

Python 3.12: Follow standard conventions

## Recent Changes
- 005-report-file-export: Added DOCX export (docx-js), pandoc (apt), updated company_data skill Steps 6–8
- 004-entra-auth: Added Python 3.12 + Chainlit 2.10+ (built-in OAuth/Azure AD support), python-dotenv (env loading)
- 003-agent-sdk-mcp: Added Python 3.12 + `claude-agent-sdk`, `chainlit>=2.10.0`, `anthropic`, `pydantic>=2.0`


<!-- MANUAL ADDITIONS START -->

## Architecture: Persistent ClaudeSDKClient in src/app.py

The chatbot uses `ClaudeSDKClient` (not `query()`) for a **persistent subprocess per browser session**. The `claude` subprocess and MCP servers start once in `on_chat_start` and stay alive until `on_chat_end` (tab close). Each user message calls `client.query(prompt)` + `client.receive_response()` on the existing subprocess — no per-prompt MCP reconnection.

**Session lifecycle:**
- `on_chat_start`: create `ClaudeSDKClient(options)`, `await client.connect()`, store in `cl.user_session`
- `on_message`: `await client.query(prompt)`, iterate `client.receive_response()`
- `on_chat_end`: `await client.disconnect()` — stops subprocess, cleans up MCP connections

**Message types from `client.receive_response()`:**

| Message type | What it carries | Action |
|---|---|---|
| `SystemMessage` | System prompt | Ignore |
| `AssistantMessage` | `ToolUseBlock` (id + name) for tool calls, `ThinkingBlock` | Parse `ToolUseBlock` to map `tool_use_id → tool_name` and create "call" steps. Skip blocks named `"ToolSearch"` (SDK internal). |
| `UserMessage` (tool_use_result has `"matches"`) | ToolSearch result (deferred tool resolution) | Skip — SDK internal |
| `UserMessage` (content is `TextBlock("Tool loaded.")`) | Tool loaded confirmation | Skip — SDK internal |
| `UserMessage` (actual data) | `ToolResultBlock` with `tool_use_id` + data | Create "result" step. Look up tool name from `tool_names[tool_use_id]`. |
| `StreamEvent` | Final response deltas (thinking, text, tool_use for last turn only) | Stream to UI via `cl.Step` / `cl.Message` |
| `ResultMessage` | Cost/usage info | Finalize UI messages |

**Key insight:** `StreamEvent` only fires for the FINAL assistant turn. Intermediate tool calls/results come as `AssistantMessage`/`UserMessage`. Loading one MCP tool loads ALL tools from that server (no subsequent ToolSearch). No `resume=` needed — the persistent subprocess maintains conversation context.

## Deployment: Azure Container Apps

- **Registry:** `customerdemoacr.azurecr.io`
- **App:** `customerdemo` in `customerdemo-rg` (uksouth)
- **Build:** `az acr build --registry customerdemoacr --image customerdemo:latest .`
- **Update:** `az containerapp update --name customerdemo --resource-group customerdemo-rg --image customerdemoacr.azurecr.io/customerdemo:latest --revision-suffix "fix$(date +%s)"`
- **Always use `--revision-suffix`** with a unique value — same image tag won't trigger new revision otherwise
- **`CHAINLIT_URL`** must be set to `https://customerdemo.gentlestone-756a4b9e.uksouth.azurecontainerapps.io` in container env vars for OAuth redirect
- **Secrets are runtime env vars**, never baked into the image. See `docs/azure-container-deployment_bash.md` step 7 for full list.
- **Existing env vars are preserved** by `az containerapp update` unless explicitly overwritten.

## Local Development

- **Start:** `unset CLAUDECODE && export CHAINLIT_URL=http://localhost:8000 && uv run chainlit run src/app.py --host 0.0.0.0 --port 8000`
- **Must unset `CLAUDECODE`** env var (set when running inside Claude Code) — otherwise Agent SDK subprocess fails with "cannot launch inside another session"
- **Must set `CHAINLIT_URL=http://localhost:8000`** — otherwise OAuth redirects to prod URL from `.env`
- **`.env` quirk:** Line 24 (`AUTH_MICROSOFT_ENTRA_ID_SECRET`) had a trailing `"` that broke `source .env`. Fixed.

## Chainlit UI Rendering Gotchas

- **`@` signs in `cl.Step.output` are rendered as Chainlit mentions**, silently swallowing `@word` from displayed text. For example, `from:@nokia.com` in a tool output renders as `from:.com` because `@nokia` is consumed as a mention tag.
  - **Fix**: Wrap any output that may contain `@` in markdown code fences (`` ``` ``). Code blocks prevent mention parsing. Zero-width space (`\u200b`) and backslash escaping (`\@`) do NOT work.
  - Applied in `src/app.py`: tool call step output, streaming tool input display, and tool result step output are all wrapped in code fences.

## ALLOWED_TOOLS in mcp_config.py

The `ALLOWED_TOOLS` list in `src/agents/mcp_config.py` must include ALL tools the agent needs — both MCP tools and built-in Claude Code CLI tools. If a built-in tool is missing, the agent gets permission errors at runtime.

**Built-in tools currently in the allowlist**: `WebSearch`, `WebFetch`, `Read`, `Grep`, `Glob`, `Bash`, `Write`, `Agent`.

When adding new tool capabilities, always check that the tool name is in `ALLOWED_TOOLS`.

## MS365 Email Script

Email search uses `.claude/skills/company_data/scripts/ms365_mail.py` (run via Bash, not MCP). Uses client credentials auth with Microsoft Graph API. Credentials loaded from `.env` (`MS365_MCP_CLIENT_ID`, `MS365_MCP_CLIENT_SECRET`, `MS365_MCP_TENANT_ID`, `MS365_MCP_TARGET_USER`).

- **KQL domain syntax**: Use bare domain in `from:` / `to:` fields (e.g., `from:nokia.com`), not `from:@nokia.com`.
- Usage documented in `.claude/skills/company_data/SKILL.md` Source 3 section.

## Tool Call Display in UI

Tool call steps show calling parameters (Bash command, file paths, search queries, etc.) via `_format_tool_input()` in `src/app.py`. Parameters are rendered inside markdown code blocks. Key parameters shown per tool type:
- `Bash`: `command`
- `Read`/`Write`: `file_path`
- `Grep`: `pattern`, `path`, `glob`
- `WebSearch`: `query`
- MCP tools: all params

## File Detection & Download (005-report-file-export)

After every agent response, `src/app.py` scans tool results for generated `.pdf`, `.pptx`, `.docx`, and `.xlsx` files:
- **Write tool**: `_detect_file_path()` checks if `file_path` ends with `.pdf`/`.pptx`/`.docx`/`.xlsx`
- **Bash output**: `_detect_file_paths_in_text()` regex-extracts absolute paths ending with `.pdf`/`.pptx`/`.docx`/`.xlsx`
- Detected files are deduplicated and served as `cl.File` download links after `ResultMessage`

The generation logic lives in the `company_data` skill (Steps 5–10), not in app.py code:
- **Step 5**: Mandatory report synthesis and on-screen display (saves markdown to `/tmp/reports/`)
- **Step 6**: Agent asks user which export formats they want (PDF, DOCX, PPTX, XLSX)
- **Step 7**: Optional PDF generation (markdown → weasyprint → PDF)
- **Step 8**: Optional DOCX generation using docx-js (Node.js `docx` npm package)
- **Step 9**: Optional PPTX generation using PptxGenJS (Node.js)
- **Step 10**: Optional XLSX generation using the xlsx agent skill

**CRITICAL**: All file exports (Steps 7–10) are generated **one at a time, sequentially** — never in parallel. Each file must complete and display its download icon before the next one starts. Parallel generation overloads memory.

Files are written to `/tmp/reports/<session_id>/` (ephemeral, no persistence).

**Dependencies**: `weasyprint>=62.0`, `markdown>=3.6` (Python); `pandoc` (apt); `pptxgenjs`, `docx` (Node.js, globally pre-installed in Docker).

**Skills loaded**: `company_data`, `pdf`, `pptx`, `docx`, `xlsx` — all listed in `SKILLS` in `src/app.py`.

## Debugging Log

`docs/azure-container-debugging-log.md` — documents 10 issues fixed during deployment. Key lessons on SDK message types, streaming, MCP tool loading, OAuth, Docker, and Azure Container Apps.
<!-- MANUAL ADDITIONS END -->
