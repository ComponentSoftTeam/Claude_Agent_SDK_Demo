# Research: 005-report-file-export

**Date**: 2026-03-12

## Decision 1: PDF Generation Library

**Decision**: Use `weasyprint` for Markdown-to-PDF conversion.

**Rationale**: The agent needs to convert the Markdown synthesis report to a well-formatted PDF. WeasyPrint renders HTML/CSS to PDF, so the flow is Markdown → HTML (via Python `markdown` library) → PDF (via WeasyPrint). This preserves headings, lists, tables, and basic formatting naturally. It's mature, widely used, and produces professional-looking output.

**Alternatives considered**:
- `fpdf2`: Pure Python, no system dependencies, but very limited formatting support (no Markdown/HTML rendering — would require manual line-by-line layout).
- `reportlab`: Powerful but low-level; requires building the PDF page-by-page programmatically. Overkill for converting a Markdown document.
- `pypdf`: Already in the `pdf` skill, but it's for reading/merging PDFs, not creating from text content.

**Dependencies to add**: `weasyprint`, `markdown` in `pyproject.toml`. WeasyPrint requires system libraries (`pango`, `cairo`, `gdk-pixbuf`) — these must be added to the Dockerfile.

## Decision 2: PPTX Generation Approach

**Decision**: Use `PptxGenJS` (Node.js) as documented in the existing `pptx` skill.

**Rationale**: The `pptx` skill already has comprehensive documentation for PptxGenJS including slide creation, text formatting, tables, charts, and known pitfalls. The agent generates a Node.js script via Write, then runs it via Bash. No new library decisions needed — just follow the existing skill's patterns.

**Alternatives considered**:
- `python-pptx`: Would need to be installed; less documented in this project. The pptx skill is already built around PptxGenJS.

**Dependencies**: Node.js + `pptxgenjs` npm package. Node.js is already available in the Docker image (used for MCP servers via `npx`). PptxGenJS can be installed at runtime by the agent via `npm install pptxgenjs` or pre-installed.

## Decision 3: File Output Location Convention

**Decision**: Files are written to `/tmp/reports/<session_id>/` where `<session_id>` is the Chainlit session ID. Filenames follow a fixed pattern: `research_report.pdf` and `research_deck.pptx`.

**Rationale**: Using `/tmp` avoids permissions issues and filesystem bloat (cleared on container restart). The session ID namespace prevents file collisions between concurrent users. The skill instructions will tell the agent to use this path pattern.

**Alternatives considered**:
- `output/<customer>/`: Matches the app-features.md convention, but the customer name may contain special characters that break file paths, and it persists across restarts (disk bloat in container).
- Working directory: Risk of file collisions and no cleanup.

## Decision 4: File Detection Mechanism in app.py

**Decision**: Scan `Write` tool results and `Bash` tool outputs for file paths ending in `.pdf` or `.pptx`. When detected, attach the file as a `cl.File` element on the next `cl.Message`.

**Rationale**: The agent creates files via `Write` (Python scripts) and `Bash` (running them). app.py already processes all tool results (ToolUseBlock for calls, ToolResultBlock for results). We can inspect the `Write` tool's `file_path` parameter for `.pdf`/`.pptx` extensions. For `Bash`-created files, the skill instructs the agent to output the final file path, which we scan in the result text. This requires minimal code changes — just adding a detection check in the existing tool result handling and a file attachment step after the ResultMessage.

**Alternatives considered**:
- Agent outputs a special marker (e.g., `[DOWNLOAD: path]`): Would require parsing the streamed text, which is fragile and mixes data/control concerns.
- Polling a known directory: Race conditions, complex, unnecessary.

## Decision 5: Skill Loading for PDF and PPTX

**Decision**: Add `pdf` and `pptx` to the `SKILLS` list in `src/app.py` so their instructions are included in the system prompt. The `company_data` skill's workflow steps will reference concepts from these skills.

**Rationale**: The agent needs the `pdf` skill to know how to use WeasyPrint/markdown and the `pptx` skill to know how to use PptxGenJS. These skills are already present in `.claude/skills/` — they just need to be loaded into the agent's context. The `company_data` skill workflow will add steps like "generate a PDF using the pdf skill" and "generate a PPTX using the pptx skill".

## Decision 6: Dockerfile Changes for WeasyPrint

**Decision**: Add system dependencies for WeasyPrint to the Dockerfile: `pango`, `cairo`, `gdk-pixbuf2`, `fontconfig`, and basic fonts.

**Rationale**: WeasyPrint requires these native libraries for HTML-to-PDF rendering. They're standard system packages available in Alpine/Debian Docker base images.

## Decision 7: PptxGenJS Pre-installation

**Decision**: Pre-install `pptxgenjs` in the Docker image via `npm install -g pptxgenjs` rather than having the agent install it at runtime.

**Rationale**: Runtime npm installs add latency (5-15 seconds) to every PPTX generation, are fragile (network dependency), and fail in air-gapped environments. Pre-installing is reliable and fast.
