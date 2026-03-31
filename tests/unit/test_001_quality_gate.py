import subprocess
import textwrap


def test_ruff_available():
    result = subprocess.run(
        ["uv", "run", "ruff", "--version"], capture_output=True, text=True
    )
    assert result.returncode == 0, f"ruff not available: {result.stderr}"


def test_black_available():
    result = subprocess.run(
        ["uv", "run", "black", "--version"], capture_output=True, text=True
    )
    assert result.returncode == 0, f"black not available: {result.stderr}"


def test_ruff_passes_on_clean_code(tmp_path):
    clean = tmp_path / "clean.py"
    clean.write_text(
        textwrap.dedent(
            """\
            def add(a: int, b: int) -> int:
                return a + b
            """
        )
    )
    result = subprocess.run(
        ["uv", "run", "ruff", "check", str(clean)], capture_output=True, text=True
    )
    assert result.returncode == 0, f"ruff failed: {result.stdout}{result.stderr}"


def test_black_passes_on_formatted_code(tmp_path):
    formatted = tmp_path / "formatted.py"
    formatted.write_text(
        textwrap.dedent(
            """\
            def add(a: int, b: int) -> int:
                return a + b
            """
        )
    )
    result = subprocess.run(
        ["uv", "run", "black", "--check", str(formatted)],
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, f"black check failed: {result.stdout}{result.stderr}"
