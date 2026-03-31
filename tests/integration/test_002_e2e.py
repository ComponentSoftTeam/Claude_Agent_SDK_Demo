"""Playwright E2E browser tests for 002-chatbot-foundation.

These tests require a running Chainlit server on port 8000:
    uv run chainlit run src/app.py --host 0.0.0.0 --port 8000

Run non-LLM Playwright tests (fast, SC-001):
    uv run pytest tests/integration/test_002_e2e.py -m "playwright and not llm" -v

Run LLM streaming tests (slow, requires live API key, SC-002):
    uv run pytest tests/integration/test_002_e2e.py -m "playwright and llm" -v

Tests skip automatically when the server is not reachable.
"""

import asyncio
import time

import pytest
from playwright.async_api import Page, async_playwright

APP_URL = "http://localhost:8000"

# Chainlit renders messages as divs with role="article" (confirmed via DOM inspection)
MSG_SELECTOR = '[role="article"]'


async def _server_reachable() -> bool:
    """Return True if the Chainlit server is reachable on port 8000."""
    try:
        _, writer = await asyncio.wait_for(
            asyncio.open_connection("localhost", 8000), timeout=1.0
        )
        writer.close()
        await writer.wait_closed()
        return True
    except Exception:
        return False


async def _count_messages(page: Page) -> int:
    return await page.evaluate(
        f"() => document.querySelectorAll('{MSG_SELECTOR}').length"
    )


@pytest.mark.playwright
@pytest.mark.asyncio
@pytest.mark.performance
async def test_ui_loads_within_5s():
    """SC-001: Chat interface loads within 5 seconds (T011).

    Navigates to http://localhost:8000, asserts the page title/heading is
    visible and the chat input element is present within 5 seconds.

    Skipped automatically when the Chainlit server is not running.
    """
    if not await _server_reachable():
        pytest.skip(
            "Chainlit server not running on port 8000 — start with: "
            "uv run chainlit run src/app.py --host 0.0.0.0 --port 8000"
        )

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        page: Page = await browser.new_page()

        start = time.monotonic()
        await page.goto(APP_URL, timeout=10_000)
        await page.wait_for_load_state("networkidle", timeout=10_000)

        # Assert the chat input appears within 5 seconds of navigation start
        await page.wait_for_selector("textarea", timeout=5_000)
        elapsed = time.monotonic() - start

        title = await page.title()
        assert title, "Page must have a non-empty title"

        await browser.close()

    assert elapsed < 5.0, f"SC-001 FAIL: UI took {elapsed:.2f}s to load (limit 5s)"


@pytest.mark.playwright
@pytest.mark.llm
@pytest.mark.asyncio
async def test_streaming_tokens_appear_within_15s():
    """SC-002: Streaming tokens appear within 15 seconds of message submit (T012).

    Types 'Hello' into the chat input, submits, then polls for a second
    role="article" element (the assistant response) to appear within 15 seconds.

    Requires a running Chainlit server AND a live ANTHROPIC_API_KEY.
    Skipped automatically when the server is not running.

    Note: Chainlit renders messages as div[role="article"] elements.
    wait_for_function conflicts with pytest-asyncio's session event loop, so
    we use a simple asyncio polling loop instead.
    """
    if not await _server_reachable():
        pytest.skip(
            "Chainlit server not running on port 8000 — start with: "
            "uv run chainlit run src/app.py --host 0.0.0.0 --port 8000"
        )

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        page: Page = await browser.new_page()
        await page.goto(APP_URL, timeout=10_000)
        await page.wait_for_load_state("networkidle", timeout=10_000)

        input_locator = page.get_by_role("textbox")
        await input_locator.wait_for(timeout=10_000)

        # Capture baseline BEFORE submit (0 messages in a fresh session)
        initial_count = await _count_messages(page)

        # press_sequentially fires React onChange events, enabling the send btn
        await input_locator.press_sequentially("Hello")
        await input_locator.press("Enter")

        # Poll for the assistant response to appear (SC-002: first token < 15s).
        # Uses a Python polling loop to avoid wait_for_function's incompatibility
        # with pytest-asyncio's session-scoped event loop.
        # Expects: user msg + assistant msg > initial + 1 (needs at least 2 new)
        start = time.monotonic()
        deadline = start + 15.0

        while time.monotonic() < deadline:
            if await _count_messages(page) > initial_count + 1:
                break
            await asyncio.sleep(0.25)
        else:
            elapsed = time.monotonic() - start
            pytest.fail(
                f"SC-002 FAIL: No assistant response appeared within "
                f"{elapsed:.1f}s (limit 15s)"
            )

        elapsed = time.monotonic() - start
        await browser.close()

    assert (
        elapsed < 15.0
    ), f"SC-002 FAIL: First streaming token took {elapsed:.2f}s (limit 15s)"
