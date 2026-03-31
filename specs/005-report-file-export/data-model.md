# Data Model: 005-report-file-export

**Date**: 2026-03-12

## Entities

### Generated File

Represents a downloadable file produced by the agent during a session.

| Attribute     | Description                                              |
|---------------|----------------------------------------------------------|
| file_path     | Absolute path to the generated file on the server        |
| file_type     | Type of file: `pdf` or `pptx`                           |
| display_name  | User-facing filename (e.g., `research_report.pdf`)       |
| session_id    | Chainlit session ID that owns this file                  |
| created_at    | Timestamp of file creation (from filesystem)             |

**Lifecycle**: Created by the agent via tool calls → detected by app.py → served as `cl.File` → deleted on container restart (ephemeral `/tmp` storage).

**No database storage**: Files exist only on the local filesystem in `/tmp/reports/<session_id>/`. No persistence across sessions or container restarts.

### Detected File Paths (in-memory)

During message processing, app.py accumulates detected file paths in a list scoped to the current message handler invocation.

| Attribute     | Description                                              |
|---------------|----------------------------------------------------------|
| path          | Absolute file path extracted from tool results           |
| source_tool   | Tool that produced the file (`Write` or `Bash`)          |

**Lifecycle**: Populated during `on_message` → consumed after `ResultMessage` to create `cl.File` elements → discarded (not stored in session).

## Relationships

```
Session 1──* Generated File
Generated File ──1 cl.File element (Chainlit)
```

## State Transitions

### Report Session Flow

```
[Research in progress]
    → Report streamed to chat
    → [PDF generation: agent writes script + runs it]
    → PDF file detected in tool results
    → cl.File + download link displayed
    → [Agent asks: "Slide deck?"]
    → User responds
    → YES: [PPTX generation: agent writes script + runs it]
           → PPTX file detected
           → cl.File + download link displayed
    → NO: Session continues normally
```
