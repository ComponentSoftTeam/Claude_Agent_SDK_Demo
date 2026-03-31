# Implementation Plan: 005-report-file-export

**Branch**: `erno` | **Date**: 2026-03-12 | **Spec**: [spec.md](spec.md)
**Input**: Feature specification from `specs/005-report-file-export/spec.md`

## Summary

Add automatic PDF export and optional PPTX slide deck generation to the company research workflow. The generation logic lives entirely in the `company_data` skill instructions (not in application code). The only app.py change is detecting generated files in tool results and attaching them as downloadable `cl.File` elements. PDF uses WeasyPrint (Markdown → HTML → PDF); PPTX uses PptxGenJS (existing pptx skill).

## Technical Context

**Language/Version**: Python 3.12
**Primary Dependencies**: chainlit>=2.10.0, claude-agent-sdk, weasyprint (NEW), markdown (NEW), pptxgenjs (Node.js, NEW pre-install)
**Storage**: Ephemeral `/tmp/reports/<session_id>/` — no persistent storage
**Testing**: pytest + pytest-asyncio (unit), Playwright MCP (E2E GUI)
**Target Platform**: Linux (Docker container on Azure Container Apps)
**Project Type**: Web service (Chainlit chat app)
**Performance Goals**: PDF generation <30s, PPTX generation <2min (per SC-002, SC-004)
**Constraints**: Skill-driven architecture — no new Python modules or subagents for file generation
**Scale/Scope**: Single concurrent user per session; files ephemeral per session

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| Principle | Status | Notes |
|-----------|--------|-------|
| I. Code Quality | PASS | Only `src/app.py` changes (file detection); ruff/black apply as usual |
| II. Testing Standards | PASS | Layer 1: unit tests for file detection logic. Layer 3: E2E Playwright test for PDF download link appearing. Integration tests for agent flow deferred (complex, LLM-dependent). |
| III. UX Consistency | PASS | Download links use `cl.File` (native Chainlit element). Error messages follow existing pattern. Agent asks for PPTX in natural language (consistent with existing chat style). |
| IV. Performance | PASS | PDF generation <30s target documented. No parallel subagent changes needed (sequential: report → PDF → ask → PPTX). Model assignment unchanged. |
| V. Simplicity & Safety | PASS | No new subagents. No new tool allowlist entries (Write + Bash already allowed). No hooks. Skill-driven approach is minimal code change. |

**Post-Phase 1 re-check**: All gates still pass. Design adds no new complexity patterns — file detection is a simple path-matching filter in existing tool result handling.

## Project Structure

### Documentation (this feature)

```text
specs/005-report-file-export/
├── spec.md
├── plan.md              # This file
├── research.md          # Phase 0 output
├── data-model.md        # Phase 1 output
├── checklists/
│   └── requirements.md
└── tasks.md             # Phase 2 output (created by /speckit.tasks)
```

### Source Code (repository root)

```text
src/
├── app.py               # MODIFY: add file detection + cl.File attachment
└── prompts/
    └── system_prompt.txt # MODIFY: reference pdf/pptx skills

.claude/skills/
├── company_data/
│   └── SKILL.md          # MODIFY: add PDF + PPTX workflow steps
├── pdf/
│   └── SKILL.md          # NO CHANGE (already has creation instructions)
└── pptx/
    └── SKILL.md          # NO CHANGE (already has PptxGenJS instructions)

Dockerfile                # MODIFY: add weasyprint system deps + pptxgenjs
pyproject.toml            # MODIFY: add weasyprint + markdown dependencies
```

**Structure Decision**: Minimal changes to existing structure. One source file modified (app.py), one skill file extended (company_data), and build files updated (Dockerfile, pyproject.toml). No new modules or directories created.

## Implementation Design

### Change 1: company_data Skill — Workflow Extension

Extend the "Give me a summary / overview / tell me about company X" workflow in `.claude/skills/company_data/SKILL.md` with new steps after Source 4:

**Step 5 — PDF Report Generation (MANDATORY):**
1. Create output directory via Bash: `mkdir -p /tmp/reports/{session_id}/`
2. Save the final synthesis report as Markdown to `/tmp/reports/{session_id}/research_report.md`
2. Write a Python script (`/tmp/reports/convert_to_pdf.py`) that:
   - Reads the Markdown file
   - Converts to HTML via `markdown` library (with `tables` and `fenced_code` extensions)
   - Wraps in a styled HTML template (professional headings, fonts, margins)
   - Converts to PDF via `weasyprint.HTML(string=html).write_pdf(output_path)`
   - Output: `/tmp/reports/{session_id}/research_report.pdf`
3. Run the script via Bash: `python /tmp/reports/{session_id}/convert_to_pdf.py`
4. Confirm the PDF was created successfully
5. Tell the user the report is available for download

**Step 6 — Slide Deck Prompt:**
- Ask the user: "Would you like a slide deck version of this report as well?"
- Wait for the user's response

**Step 7 — PPTX Generation (only if user confirms):**
1. Write a Node.js script (`/tmp/reports/{session_id}/create_deck.js`) using PptxGenJS
2. Slide structure:
   - Slides 1–8: Source 1 (EODHD) — company overview, financials, stock performance, news, sentiment
   - Slides 9–10: Source 2 (Investor Relations) — latest reports, key findings
   - Slides 11–12: Source 3 (Email Correspondence) — communication summary
   - Slides 13–14: Source 4 (Order History) — order volume, trends
3. Run via Bash: `node /tmp/reports/{session_id}/create_deck.js`
4. Output: `/tmp/reports/{session_id}/research_deck.pptx`

### Change 2: app.py — File Detection and Download Links

Add file detection logic to the existing `on_message` handler (~30 lines):

1. **Track generated files**: Maintain `detected_files: list[tuple[str, str]]` (path, display_name) in the message handler.
   - When processing `AssistantMessage` with `ToolUseBlock` where `name == "Write"` and `input["file_path"]` ends with `.pdf` or `.pptx`, record it.
   - When processing tool-result `UserMessage` for Bash commands, scan the result text for absolute file paths ending with `.pdf` or `.pptx` (regex: `/[\w/.-]+\.(?:pdf|pptx)\b/`). The skill instructions tell the agent to print the output file path after generation.

2. **Attach files after ResultMessage**: After `ResultMessage` is received and `answer_msg` finalized, for each detected file (deduplicated by path):
   - Verify the file exists on disk (`Path(path).is_file()`)
   - Create `cl.File(name=display_name, path=path, display="inline")`
   - Send a `cl.Message` with the file as an element

### Change 3: Skill Loading

Update `SKILLS` list in `src/app.py`:
```python
SKILLS: list[str] = [
    "company_data",
    "pdf",
    "pptx",
]
```

### Change 4: Dependencies

**pyproject.toml**:
```toml
"weasyprint>=62.0",
"markdown>=3.6",
```

**Dockerfile** additions:
```dockerfile
# WeasyPrint system dependencies
RUN apt-get update && apt-get install -y \
    libpango-1.0-0 libpangocairo-1.0-0 libcairo2 \
    libgdk-pixbuf-2.0-0 libffi-dev fonts-liberation \
    && rm -rf /var/lib/apt/lists/*

# Pre-install PptxGenJS
RUN npm install -g pptxgenjs
```

### Change 5: System Prompt Update

Add to `src/prompts/system_prompt.txt`:
```
- When the company_data skill workflow instructs you to generate a PDF or PPTX file, follow the pdf skill and pptx skill instructions respectively for the file creation steps.
```

## Complexity Tracking

| Deviation | Principle | Justification | Simpler Alternative Rejected |
|-----------|-----------|---------------|------------------------------|
| Layer 2 integration tests deferred | II. Testing Standards | Agent flow tests require live LLM calls, MCP servers, and file system side effects — high flakiness and cost. Layer 1 (unit) covers detection logic deterministically; Layer 3 (E2E Playwright) covers full user journey including file download. Together they provide sufficient coverage. | Writing integration tests that mock the entire SDK message stream — rejected because the mock would duplicate the E2E test logic without adding meaningful signal. |

All other changes are minimal:
- 1 skill file extended (company_data SKILL.md)
- 1 source file modified (app.py — ~30 lines added for file detection)
- 2 build files updated (Dockerfile, pyproject.toml)
- 1 config line added (SKILLS list)
- 1 system prompt line added
