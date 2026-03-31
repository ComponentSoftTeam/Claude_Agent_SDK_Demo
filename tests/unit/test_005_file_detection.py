"""Unit tests for file detection helpers (005-report-file-export).

Tests _detect_file_path() and _detect_file_paths_in_text() from src/app.py.
TDD: These tests are written BEFORE the implementation (Red phase).
"""

from src.app import _detect_file_path, _detect_file_paths_in_text

# ---------------------------------------------------------------------------
# _detect_file_path(tool_name, tool_input) -> str | None
# ---------------------------------------------------------------------------


class TestDetectFilePath:
    """Test _detect_file_path: returns path for Write tool with .pdf/.pptx."""

    def test_write_pdf(self):
        path = "/tmp/reports/abc/report.pdf"
        result = _detect_file_path("Write", {"file_path": path})
        assert result == path

    def test_write_pptx(self):
        result = _detect_file_path("Write", {"file_path": "/tmp/reports/abc/deck.pptx"})
        assert result == "/tmp/reports/abc/deck.pptx"

    def test_write_python_file_ignored(self):
        result = _detect_file_path("Write", {"file_path": "/tmp/convert.py"})
        assert result is None

    def test_write_markdown_file_ignored(self):
        result = _detect_file_path("Write", {"file_path": "/tmp/report.md"})
        assert result is None

    def test_write_txt_file_ignored(self):
        result = _detect_file_path("Write", {"file_path": "/tmp/notes.txt"})
        assert result is None

    def test_non_write_tool_ignored(self):
        result = _detect_file_path("Read", {"file_path": "/tmp/report.pdf"})
        assert result is None

    def test_bash_tool_ignored(self):
        result = _detect_file_path("Bash", {"command": "python convert.py"})
        assert result is None

    def test_empty_input(self):
        result = _detect_file_path("Write", {})
        assert result is None

    def test_missing_file_path_key(self):
        result = _detect_file_path("Write", {"content": "hello"})
        assert result is None


# ---------------------------------------------------------------------------
# _detect_file_paths_in_text(text) -> list[str]
# ---------------------------------------------------------------------------


class TestDetectFilePathsInText:
    """Test _detect_file_paths_in_text: extracts absolute .pdf/.pptx paths from text."""

    def test_single_pdf_path(self):
        text = "PDF saved to /tmp/reports/abc/research_report.pdf"
        result = _detect_file_paths_in_text(text)
        assert result == ["/tmp/reports/abc/research_report.pdf"]

    def test_single_pptx_path(self):
        text = "Deck saved to /tmp/reports/abc/research_deck.pptx"
        result = _detect_file_paths_in_text(text)
        assert result == ["/tmp/reports/abc/research_deck.pptx"]

    def test_multiple_paths(self):
        text = (
            "Generated /tmp/reports/abc/report.pdf and "
            "/tmp/reports/abc/deck.pptx successfully."
        )
        result = _detect_file_paths_in_text(text)
        assert "/tmp/reports/abc/report.pdf" in result
        assert "/tmp/reports/abc/deck.pptx" in result
        assert len(result) == 2

    def test_no_matching_paths(self):
        text = "All done! No files were generated."
        result = _detect_file_paths_in_text(text)
        assert result == []

    def test_non_pdf_pptx_extensions_ignored(self):
        text = "Wrote /tmp/reports/abc/convert.py and /tmp/reports/abc/report.md"
        result = _detect_file_paths_in_text(text)
        assert result == []

    def test_relative_paths_ignored(self):
        text = "Output at report.pdf in the current directory"
        result = _detect_file_paths_in_text(text)
        assert result == []

    def test_empty_string(self):
        result = _detect_file_paths_in_text("")
        assert result == []

    def test_path_with_dashes_and_underscores(self):
        text = "File at /tmp/my-reports/session_123/final-report.pdf"
        result = _detect_file_paths_in_text(text)
        assert result == ["/tmp/my-reports/session_123/final-report.pdf"]
