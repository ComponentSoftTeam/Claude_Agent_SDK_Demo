"""E2E browser tests for 003-agent-sdk-mcp.

Auto-starts the Chainlit server via subprocess if it is not already running.
Verifies that the app starts, the chat interface loads, and simple questions
receive real responses through the full browser → Chainlit → Agent SDK → MCP
pipeline.

Run all E2E tests:
    uv run pytest tests/integration/test_003_e2e.py -v

Run UI-only (no LLM calls, no API key required):
    uv run pytest tests/integration/test_003_e2e.py -m "playwright and not llm" -v

Run LLM tests (requires ANTHROPIC_API_KEY + EODHD_API_KEY):
    uv run pytest tests/integration/test_003_e2e.py -m "playwright and llm" -v
"""

import asyncio
import os
import re
import socket
import subprocess
import time
from pathlib import Path

import pytest
from playwright.async_api import Page, async_playwright

APP_URL = "http://localhost:8000"
MSG_SELECTOR = '[role="article"]'
_ROOT = Path(__file__).parents[2]


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _reachable(timeout: float = 1.0) -> bool:
    """Return True if the Chainlit server is reachable on port 8000."""
    try:
        with socket.create_connection(("localhost", 8000), timeout=timeout):
            return True
    except Exception:
        return False


async def _count_messages(page: Page) -> int:
    return await page.evaluate(
        f"() => document.querySelectorAll('{MSG_SELECTOR}').length"
    )


async def _wait_for_response(page: Page, baseline: int, timeout_s: float) -> bool:
    """Poll until the assistant response appears.

    Requires at least 2 new role=article elements beyond baseline (the user
    message counts as one, the assistant response as the second).
    """
    deadline = time.monotonic() + timeout_s
    while time.monotonic() < deadline:
        if await _count_messages(page) > baseline + 1:
            return True
        await asyncio.sleep(0.3)
    return False


async def _all_message_text(page: Page) -> str:
    """Return innerText of all role=article elements joined with newlines."""
    return await page.evaluate(
        f"() => Array.from(document.querySelectorAll('{MSG_SELECTOR}'))"
        f".map(e => e.innerText).join('\\n')"
    )


async def _wait_for_text_matching(
    page: Page, pattern: str, timeout_s: float
) -> str | None:
    """Poll until combined article text matches pattern; None on timeout."""
    deadline = time.monotonic() + timeout_s
    while time.monotonic() < deadline:
        text = await _all_message_text(page)
        if re.search(pattern, text):
            return text
        await asyncio.sleep(0.5)
    return None


# ---------------------------------------------------------------------------
# Fixture: auto-start Chainlit server
# ---------------------------------------------------------------------------


@pytest.fixture(scope="module")
def chainlit_server():
    """Start Chainlit server if not already running; shut it down after the module.

    Unsets CLAUDECODE from the subprocess environment so the server process can
    spawn nested Agent SDK sessions (CLAUDECODE blocks the SDK when set).

    If the server is already running on port 8000 it is used as-is and NOT
    shut down after tests (assumed to be a manual developer instance).
    """
    already_running = _reachable()
    proc = None

    if not already_running:
        env = os.environ.copy()
        env.pop("CLAUDECODE", None)  # allow nested Agent SDK sessions in the server
        # DATABASE_URL (used by MSSQL MCP) is also read by Chainlit as its own
        # data-layer URL, causing an asyncpg import error (asyncpg is not installed).
        # Unset it so Chainlit runs with in-memory storage (the intended behaviour).
        env.pop("DATABASE_URL", None)

        proc = subprocess.Popen(
            [
                "uv",
                "run",
                "chainlit",
                "run",
                "src/app.py",
                "--host",
                "0.0.0.0",
                "--port",
                "8000",
            ],
            cwd=_ROOT,
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )

        deadline = time.monotonic() + 30.0
        started = False
        while time.monotonic() < deadline:
            if _reachable(timeout=0.5):
                started = True
                break
            time.sleep(0.5)

        if not started:
            proc.terminate()
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                proc.kill()
            pytest.fail("Chainlit server did not become reachable within 30 seconds")

    yield APP_URL

    if proc is not None:
        proc.terminate()
        try:
            proc.wait(timeout=10)
        except subprocess.TimeoutExpired:
            proc.kill()


# ---------------------------------------------------------------------------
# T401: App starts and chat interface loads
# ---------------------------------------------------------------------------


@pytest.mark.playwright
async def test_app_starts_and_chat_interface_loads(chainlit_server):
    """T401: Chainlit app starts and the chat textarea is visible within 10s.

    Verifies:
    - The server is reachable (started by fixture or already running)
    - The page has a non-empty title
    - A textarea (the chat input) appears within 10 seconds
    """
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        page: Page = await browser.new_page()

        start = time.monotonic()
        await page.goto(chainlit_server, timeout=15_000)
        await page.wait_for_load_state("networkidle", timeout=15_000)
        await page.wait_for_selector("textarea", timeout=10_000)
        elapsed = time.monotonic() - start

        title = await page.title()
        await browser.close()

    assert title, "Page must have a non-empty title"
    assert elapsed < 10.0, f"Chat interface took {elapsed:.2f}s to load (limit 10s)"


# ---------------------------------------------------------------------------
# T402: Simple greeting produces an assistant response
# ---------------------------------------------------------------------------


@pytest.mark.playwright
@pytest.mark.llm
async def test_greeting_produces_assistant_response(chainlit_server, anthropic_api_key):
    """T402 (LLM): Sending 'Hello' produces a non-empty assistant response within 30s.

    Verifies the happy path without tool use:
    - Message is submitted via the textarea
    - At least one new role=article element appears (assistant response)
    - The final message contains non-empty text
    """
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        page: Page = await browser.new_page()
        await page.goto(chainlit_server, timeout=15_000)
        await page.wait_for_load_state("networkidle", timeout=15_000)

        input_locator = page.get_by_role("textbox")
        await input_locator.wait_for(timeout=10_000)
        baseline = await _count_messages(page)

        await input_locator.press_sequentially("Hello")
        await input_locator.press("Enter")

        start = time.monotonic()
        appeared = await _wait_for_response(page, baseline, timeout_s=30.0)
        elapsed = time.monotonic() - start

        all_text = await _all_message_text(page)
        await browser.close()

    assert appeared, "No assistant response appeared within 30s"
    assert elapsed < 30.0, f"Response took {elapsed:.2f}s (limit 30s)"
    assert all_text.strip(), "No message text found on page"


# ---------------------------------------------------------------------------
# T403: Stock price question triggers eodhd tool use and returns a number
# ---------------------------------------------------------------------------


@pytest.mark.playwright
@pytest.mark.llm
async def test_stock_price_question_returns_number(chainlit_server, anthropic_api_key):
    """T403 (LLM): Apple stock price question returns a response containing a number.

    Validates the full end-to-end pipeline through the browser:
        browser input → Chainlit → Agent SDK → eodhd MCP server → final answer

    Waits up to 60s to account for eodhd MCP server process startup on first call.
    Asserts that the rendered response contains at least one digit (the price).
    """
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        page: Page = await browser.new_page()
        await page.goto(chainlit_server, timeout=15_000)
        await page.wait_for_load_state("networkidle", timeout=15_000)

        input_locator = page.get_by_role("textbox")
        await input_locator.wait_for(timeout=10_000)

        question = "What is the current share price of Apple? Use the eodhd tool."
        await input_locator.press_sequentially(question)
        await input_locator.press("Enter")

        # Poll until the response contains a number (the stock price).
        # This avoids false-positive fires from the user message or disclaimer articles.
        all_text = await _wait_for_text_matching(page, r"\d+\.\d+", timeout_s=60.0)
        await browser.close()

    assert all_text is not None, "No stock price number appeared in response within 60s"
    assert re.search(r"\d+\.\d+", all_text), (
        f"Response does not contain a decimal number (expected a stock price). "
        f"Got: {all_text!r}"
    )
