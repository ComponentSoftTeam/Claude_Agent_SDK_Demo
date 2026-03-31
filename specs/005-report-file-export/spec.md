# Feature Specification: Report File Export (PDF + PPTX)

**Feature Branch**: `005-report-file-export`
**Created**: 2026-03-12
**Status**: Draft
**Input**: User description: "Add PDF and PPTX report file export with Chainlit download links. Automatic PDF generation at report end; optional slide deck on user confirmation."

## Architectural Constraint: Skill-Driven, Not Code-Driven

The PDF and PPTX generation steps MUST be implemented entirely as instructions within the **`company_data` skill** (`.claude/skills/company_data/SKILL.md`), not as new application code in `src/app.py` or other program modules. The agent already executes tool calls (Write, Bash, etc.) based on skill instructions; the PDF and PPTX steps are additional instructions appended to the existing company research workflow in the skill.

This means:
- The `company_data` skill's "Common Workflows" section (specifically the "Give me a summary / overview / tell me about company X" workflow) will be extended with new steps for PDF generation, file delivery, user prompt for PPTX, and PPTX generation.
- The application code (`src/app.py`) needs only one change: detecting that the agent produced a file and attaching it as a downloadable element in the chat. The file generation itself is orchestrated by the agent following skill instructions.
- No new subagents, no new Python modules for PDF/PPTX creation logic. The agent uses its existing tools (Bash, Write) to invoke Python libraries as directed by the skill.

## Clarifications

### Session 2026-03-12

- Q: Should Source 4 (MSSQL order/pack events) be included in the slide deck? → A: Yes — 6–8 slides from Source 1, 1–2 slides each from Sources 2, 3, and 4 (confirmed, already in spec).
- Q: Does the PDF contain only the final synthesis report or also intermediate source summaries? → A: Final synthesis report only (the structured report streamed to the chat). Intermediate source summaries are not included.

## User Scenarios & Testing *(mandatory)*

### User Story 1 — Automatic PDF Report Download (Priority: P1)

After the agent finishes producing a company research report on screen (streaming thinking steps, tool calls, and tool results as it does today), the system automatically generates a PDF version of that report and presents a download link with a PDF icon at the bottom of the chat. The user clicks the link and receives the file in their browser.

**Why this priority**: The PDF is the primary deliverable — every research session produces one. This is the highest-value feature because it turns an ephemeral chat into a portable, shareable document without any extra user action.

**Independent Test**: Request a company research report (e.g. "Tell me about Nokia @nokia.com"). After the report streams to the chat, a PDF download link with icon appears at the bottom. Clicking it downloads a well-formatted PDF containing the full report text.

**Acceptance Scenarios**:

1. **Given** the agent has finished streaming the full research report to the chat, **When** the report completes, **Then** a PDF file is generated from the report content and a message with a PDF icon and a clickable download link appears at the bottom of the chat.
2. **Given** a PDF download link is displayed, **When** the user clicks it, **Then** the browser downloads the PDF file and it opens correctly in any standard PDF reader.
3. **Given** the agent is producing the report (streaming thinking, tool calls, tool results), **When** the PDF generation step begins, **Then** the user sees the same streaming feedback (thinking steps, tool calls, tool results) as for any other agent action — the PDF generation does not silently happen in the background with no UI feedback.
4. **Given** the report contains special characters, tables, bullet lists, and headings, **When** the PDF is generated, **Then** the formatting is preserved in a readable layout (headings, paragraphs, lists are visually distinct).

---

### User Story 2 — Optional Slide Deck Generation (Priority: P2)

After the PDF download link is shown, the system asks the user whether they also want a PowerPoint slide deck. If the user confirms, the agent generates a PPTX file with 6–8 slides covering the key findings from the research sources and presents another download link.

**Why this priority**: The slide deck is a high-value add-on but is optional — not every user needs presentation-ready output. It depends on the PDF feature (the report must be complete first) and takes longer to generate, so it should be a conscious user choice.

**Independent Test**: After a PDF download link appears, the system displays a yes/no prompt. Answering "yes" triggers slide deck generation with streaming progress, then a PPTX download link appears. Answering "no" ends the session normally.

**Acceptance Scenarios**:

1. **Given** the PDF download link has been presented, **When** the system prompts "Would you like a slide deck version as well?", **Then** the user can respond with a positive or negative answer.
2. **Given** the user responds positively (e.g. "yes", "sure", "please"), **When** the slide deck generation begins, **Then** the user sees streaming progress (thinking, tool calls, tool results) as the deck is being created.
3. **Given** the slide deck generation completes, **When** the PPTX file is ready, **Then** a download link with an appropriate icon appears in the chat, and clicking it downloads a valid PPTX file.
4. **Given** the user responds negatively (e.g. "no", "skip"), **When** the response is received, **Then** the session continues normally with no slide deck generated.
5. **Given** the slide deck is generated, **When** it is opened in PowerPoint or a compatible viewer, **Then** it contains 6–8 slides covering Source 1 (EODHD market data) as the main content, plus 1–2 slides each covering Source 2 (investor relations / latest reports), Source 3 (email correspondence summary), and Source 4 (order/pack event history).

---

### Edge Cases

- What happens when the report content is very short (e.g. the agent found almost no data for the company)? The PDF should still be generated with whatever content was produced, even if minimal.
- What happens when PDF generation fails (e.g. a character encoding issue or library error)? The system should display an error message in the chat and the report remains available as on-screen text. The user should not lose the report.
- What happens when the user closes the browser tab before the PDF is ready? The file is lost (no persistent storage); the user must re-run the research.
- What happens when the PPTX generation fails? An error message is displayed. The PDF and on-screen report remain available.
- What happens when the report contains images or charts from tool results? The PDF should include text content; embedded images from tool results are not required in the initial version.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: The system MUST automatically generate a PDF file from the completed research report content at the end of every company research session.
- **FR-002**: The system MUST display a download link with a PDF icon in the chat immediately after the PDF file is generated.
- **FR-003**: The PDF file MUST contain the final synthesis report text only (not intermediate source summaries), with preserved formatting (headings, lists, tables, paragraphs).
- **FR-004**: During PDF generation, the system MUST stream thinking steps, tool calls, and tool results to the chat, consistent with the existing UI behavior for all other agent actions.
- **FR-005**: After the PDF download is presented, the system MUST prompt the user with a question asking whether they want a slide deck version.
- **FR-006**: If the user confirms, the system MUST generate a PPTX slide deck containing 6–8 slides from Source 1 (EODHD market/financial data) and 1–2 slides each from Source 2 (investor relations), Source 3 (email correspondence), and Source 4 (order history).
- **FR-007**: The system MUST display a download link for the PPTX file after it is generated.
- **FR-008**: If the user declines the slide deck, the system MUST continue the session normally without generating a PPTX.
- **FR-009**: If PDF or PPTX generation fails, the system MUST display a user-friendly error message in the chat. The on-screen report and any previously generated files MUST remain accessible.
- **FR-010**: The generated files MUST be downloadable via the chat interface (clickable link that triggers a browser download).
- **FR-011**: The PDF and PPTX generation workflow MUST be defined as skill instructions in the `company_data` skill, not as application program code. The application code MUST only handle detecting generated files and presenting them as downloadable elements.
- **FR-012**: The agent MUST use its existing tool capabilities (file writing, command execution) to perform the PDF and PPTX generation, as directed by the skill instructions. No new dedicated subagents or program modules for file generation are required.

### Key Entities

- **Research Report**: The Markdown text produced by the agent, streamed to the chat. Serves as the source content for both PDF and PPTX generation.
- **PDF Export**: A formatted document version of the final synthesis report (excludes intermediate source summaries), auto-generated at session end.
- **Slide Deck (PPTX)**: A presentation summarizing key findings, generated only on user request. Structured by data source: majority of slides from Source 1, with dedicated slides for Sources 2, 3, and 4.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: 100% of completed research sessions produce a downloadable PDF without manual user action.
- **SC-002**: Users can download the PDF within 30 seconds of the report finishing on screen.
- **SC-003**: The PDF opens correctly in standard readers (Adobe Acrobat, browser PDF viewer, Preview) with readable formatting.
- **SC-004**: When the user requests a slide deck, it is generated and downloadable within 2 minutes.
- **SC-005**: The slide deck contains the specified number of slides (6–8 for Source 1, 1–2 each for Sources 2–4; total 9–14 slides).
- **SC-006**: Users see real-time streaming progress (thinking, tool steps) during both PDF and PPTX generation — no silent waiting periods.

## Assumptions

- The research report text is available as a string in the application after the agent finishes streaming. No additional API call is needed to retrieve it.
- Files are generated into a temporary location on the server and served via Chainlit's built-in file element mechanism. No persistent file storage or CDN is required.
- The agent uses a reliable Python PDF library (e.g. ReportLab, WeasyPrint, or fpdf2) via its Bash/Write tools, as instructed by the skill. No PDF library is called directly from application code.
- The agent uses PptxGenJS (Node.js, as guided by the existing `pptx` skill) via its tools, as instructed by the skill.
- The `company_data` skill's research workflow will be extended with explicit steps for PDF generation, the user prompt, and PPTX generation. These are skill instructions, not code.
- The only application code change is in `src/app.py`: detecting file outputs from the agent and attaching them as Chainlit downloadable elements (e.g. `cl.File`).
- The yes/no prompt for the slide deck is handled by the agent itself (asking the user in the chat), not by a Chainlit UI widget. The agent's next response depends on the user's reply.
