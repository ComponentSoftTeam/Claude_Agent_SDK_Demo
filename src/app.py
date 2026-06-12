"""Chainlit chatbot application — Agent-Powered Chatbot with Tool Access (003).

Entry point: uv run chainlit run src/app.py --host 0.0.0.0 --port 8000

Uses claude_agent_sdk.query() to give the chatbot live access to eodhd_data.py,
mssql_data.py, and ms365_mail.py scripts via Bash.
Session history is managed by the Agent SDK resume= mechanism.
"""

import asyncio
import logging
import os
import re
from pathlib import Path

import anthropic
import chainlit as cl
import claude_agent_sdk
from claude_agent_sdk import (
    AssistantMessage,
    ClaudeAgentOptions,
    ResultMessage,
    SystemMessage,
    UserMessage,
)
from claude_agent_sdk.types import (
    StreamEvent,
    TextBlock,
    ThinkingBlock,
    ToolResultBlock,
    ToolUseBlock,
)
from dotenv import load_dotenv
from langsmith.integrations.claude_agent_sdk import configure_claude_agent_sdk

load_dotenv()
os.environ["LANGSMITH_PROJECT"] = "Claude Agent SDK demo"

# Instrument ClaudeSDKClient for LangSmith tracing. Must access via
# module attribute (not a pre-bound local name) so the monkey-patched
# class is used when Chainlit loads this module.
configure_claude_agent_sdk()
ClaudeSDKClient = claude_agent_sdk.ClaudeSDKClient

try:
    # pytest runs from repo root — src is a package
    from src.agents.mcp_config import ALLOWED_TOOLS, load_mcp_servers
    from src.auth import set_oauth_env_vars, validate_auth_env
    from src.prompts import build_full_system_prompt
except ModuleNotFoundError:
    # Chainlit runs src/app.py directly and adds src/ to sys.path
    from agents.mcp_config import (  # type: ignore[no-redef]
        ALLOWED_TOOLS,
        load_mcp_servers,
    )
    from auth import (  # type: ignore[no-redef]
        set_oauth_env_vars,
        validate_auth_env,
    )
    from prompts import (  # type: ignore[no-redef]
        build_full_system_prompt,
    )

# ---------------------------------------------------------------------------
# Auth initialization (004-entra-auth: T019)
# Must run before Chainlit starts serving — validates env vars and maps
# AUTH_MICROSOFT_ENTRA_ID_* to OAUTH_AZURE_AD_* for Chainlit's OAuth.
# ---------------------------------------------------------------------------

_auth_config = validate_auth_env()
_auth_enabled = _auth_config is not None
set_oauth_env_vars(_auth_config)

# ---------------------------------------------------------------------------
# Path to MCP configuration (single source of truth)
# ---------------------------------------------------------------------------

MCP_JSON_PATH: Path = Path(__file__).parent / ".mcp.json"

# Chainlit requires .files/ for cl.File serving; ensure it exists
Path(__file__).parent.parent.joinpath(".files").mkdir(exist_ok=True)

# ---------------------------------------------------------------------------
# Skills to load into the system prompt (folder names under .claude/skills/)
# ---------------------------------------------------------------------------

SKILLS: list[str] = [
    "company-info",
    "country-info",
    "pdf",
    "pptx",
    "docx",
    "xlsx",
]

# ---------------------------------------------------------------------------
# Error message constants (FR-007, FR-008, contracts/agent-streaming-events.md)
# ---------------------------------------------------------------------------

ERROR_SERVICE_UNAVAILABLE = (
    "[chatbot] The AI service is currently unavailable. Please try again."
)
QUERY_TIMEOUT = 900  # 15 minutes — company-info workflow can be very long
ERROR_TIMEOUT = (
    f"[chatbot] The request timed out after {QUERY_TIMEOUT} seconds."
    " Please try again."
)
ERROR_MALFORMED_RESPONSE = (
    "[chatbot] An unexpected response was received. Please try again."
)
ERROR_GENERIC = "[chatbot] Something went wrong. Please try again."

# Keepalive interval (seconds) — must be well under Azure Container Apps'
# 4-minute (240 s) default ingress idle timeout so the WebSocket stays alive
# during long SDK operations (thinking, tool calls, web fetches).
KEEPALIVE_INTERVAL = 120

# ---------------------------------------------------------------------------
# Input validation helper (FR-009, FR-011)
# ---------------------------------------------------------------------------


def validate_message(content: str) -> dict:
    """Validate user message content.

    Returns:
        dict with keys:
            valid (bool): False if empty/whitespace-only.
            char_warning (bool): True if len(content) >= 4000.
    """
    if not content or not content.strip():
        return {"valid": False, "char_warning": False}
    return {"valid": True, "char_warning": len(content) >= 4000}


# ---------------------------------------------------------------------------
# Tool result helpers
# ---------------------------------------------------------------------------


def _format_tool_input(name: str, tool_input: dict) -> str:
    """Format tool input parameters for display in call steps.

    Shows the most relevant parameter for each built-in tool type,
    keeping the output concise and useful.
    """
    if not tool_input:
        return ""
    # Built-in tools: show the most relevant parameter
    key_params: dict[str, list[str]] = {
        "Bash": ["command"],
        "Read": ["file_path"],
        "Write": ["file_path"],
        "Glob": ["pattern", "path"],
        "Grep": ["pattern", "path", "glob"],
        "Agent": ["prompt"],
        "WebSearch": ["query"],
        "WebFetch": ["url"],
    }
    # Strip mcp__ prefix for matching
    base = name
    params_to_show = key_params.get(base)
    if params_to_show:
        parts = []
        for p in params_to_show:
            if p in tool_input:
                val = str(tool_input[p])
                if len(val) > 300:
                    val = val[:300] + "\u2026"
                parts.append(f"{p}: {val}")
        return "\n".join(parts)
    # MCP tools: show all params briefly
    parts = []
    for k, v in tool_input.items():
        val = str(v)
        if len(val) > 200:
            val = val[:200] + "\u2026"
        parts.append(f"{k}: {val}")
    return "\n".join(parts)


def _prettify_tool_name(name: str | None) -> str:
    """Clean up MCP tool names for display.

    ``mcp__ms365__verify-login`` → ``ms365 > verify-login``
    ``mcp__eodhd__get_sentiment_data`` → ``eodhd > get_sentiment_data``
    ``WebSearch`` → ``WebSearch`` (unchanged)
    """
    if not name:
        return "tool"
    if name.startswith("mcp__"):
        parts = name[5:].split("__", 1)
        if len(parts) == 2:
            return f"{parts[0]} > {parts[1]}"
        return parts[0]
    return name


def _extract_tool_result_text(sdk_msg: UserMessage) -> str:
    """Extract plain text from a UserMessage carrying a tool result."""
    content = sdk_msg.content
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts: list[str] = []
        for block in content:
            if isinstance(block, ToolResultBlock):
                if isinstance(block.content, str):
                    parts.append(block.content)
                elif isinstance(block.content, list):
                    for item in block.content:
                        if isinstance(item, dict) and item.get("type") == "text":
                            parts.append(item.get("text", ""))
        if parts:
            return "\n".join(parts)
    raw = sdk_msg.tool_use_result
    if isinstance(raw, dict):
        rc = raw.get("content", "")
        return rc if isinstance(rc, str) else str(rc)
    return str(raw) if raw else ""


def _is_tool_result_error(sdk_msg: UserMessage) -> bool:
    """Return True if the tool result indicates an error."""
    content = sdk_msg.content
    if isinstance(content, list):
        for block in content:
            if isinstance(block, ToolResultBlock) and block.is_error:
                return True
    raw = sdk_msg.tool_use_result
    if isinstance(raw, dict):
        return bool(raw.get("is_error"))
    return False


# ---------------------------------------------------------------------------
# File detection helpers (005-report-file-export)
# ---------------------------------------------------------------------------

_FILE_PATH_RE = re.compile(r"/[\w/.-]+\.(?:pdf|pptx|docx|xlsx)\b")


def _detect_file_path(tool_name: str, tool_input: dict) -> str | None:
    """Return file path if Write creates a .pdf/.pptx/.docx/.xlsx."""
    if tool_name != "Write":
        return None
    path = tool_input.get("file_path", "")
    if path and (
        path.endswith(".pdf")
        or path.endswith(".pptx")
        or path.endswith(".docx")
        or path.endswith(".xlsx")
    ):
        return path
    return None


def _detect_file_paths_in_text(text: str) -> list[str]:
    """Extract absolute .pdf/.pptx/.docx/.xlsx paths from text."""
    if not text:
        return []
    return _FILE_PATH_RE.findall(text)


# ---------------------------------------------------------------------------
# OAuth callback (004-entra-auth: T020)
# ---------------------------------------------------------------------------


if _auth_enabled:

    @cl.oauth_callback
    def oauth_callback(
        provider_id: str,
        token: str,
        raw_user_data: dict,
        default_user: cl.User,
    ) -> cl.User | None:
        """Accept all authenticated Azure AD users (FR-003)."""
        if provider_id == "azure-ad":
            return default_user
        return None


# ---------------------------------------------------------------------------
# Chainlit handlers
# ---------------------------------------------------------------------------


@cl.on_chat_start
async def on_chat_start() -> None:
    """Start a persistent Agent SDK client for this browser session.

    The bundled claude subprocess starts once here and stays alive for all
    messages in the session, avoiding per-prompt MCP server reconnection.
    """
    try:
        options = ClaudeAgentOptions(
            model="claude-sonnet-4-6",
            # model="claude-haiku-4-5",
            system_prompt=build_full_system_prompt(SKILLS),
            mcp_servers=load_mcp_servers(MCP_JSON_PATH),
            allowed_tools=ALLOWED_TOOLS,
        )
        client = ClaudeSDKClient(options=options)
        await client.connect()
        cl.user_session.set("sdk_client", client)
        print("[APP] SDK client connected successfully", flush=True)
    except Exception as exc:
        import traceback

        tb_str = traceback.format_exc()
        print(
            f"[APP ERROR] on_chat_start failed: {type(exc).__name__}: {exc}\n{tb_str}",
            flush=True,
        )
        logging.error("on_chat_start failed: %s: %s", type(exc).__name__, exc)
        raise


@cl.on_chat_end
async def on_chat_end() -> None:
    """Disconnect the Agent SDK client when the browser tab closes."""
    client: ClaudeSDKClient | None = cl.user_session.get(
        "sdk_client",
    )
    if client:
        try:
            await client.disconnect()
            print(
                "[APP] SDK client disconnected cleanly",
                flush=True,
            )
        except RuntimeError as exc:
            # "Attempted to exit cancel scope in a different task"
            # — happens when socketio triggers disconnect from a
            # different async task than the one that created the
            # client. The subprocess may still be running.
            logging.warning(
                "SDK disconnect raised RuntimeError: %s",
                exc,
            )
            print(
                "[APP WARN] SDK disconnect RuntimeError: "
                f"{exc} — subprocess may not be cleaned up",
                flush=True,
            )
        except Exception as exc:
            logging.error(
                "SDK disconnect failed: %s: %s",
                type(exc).__name__,
                exc,
            )
            print(
                f"[APP ERROR] SDK disconnect: " f"{type(exc).__name__}: {exc}",
                flush=True,
            )
        cl.user_session.set("sdk_client", None)


@cl.on_message
async def on_message(message: cl.Message) -> None:
    """Handle an incoming user message with Agent SDK streaming (T012-T020)."""
    content = message.content

    # --- Input validation (FR-009, FR-011) ---
    validation = validate_message(content)
    if not validation["valid"]:
        return
    char_warning = validation["char_warning"]

    # --- Retrieve persistent client ---
    client: ClaudeSDKClient | None = cl.user_session.get(
        "sdk_client",
    )
    if client is None:
        await cl.Message(content=ERROR_SERVICE_UNAVAILABLE).send()
        return

    # Send prompt to the existing subprocess (no new process spawned)
    await client.query(content.strip())

    # --- Streaming state ---
    # parent_msg is an invisible container for child Steps (Thinking,
    # tool calls, tool results).  Answer text streams into a separate
    # answer_msg so it appears *below* the steps in the chat timeline.
    parent_msg: cl.Message = cl.Message(content="")
    await parent_msg.send()

    answer_msg: cl.Message | None = None  # created on first text_delta

    thinking_step: cl.Step | None = None
    tool_names: dict[str, str] = {}  # tool_use_id -> tool_name
    tool_step: cl.Step | None = None
    current_tool_name: str | None = None
    tool_input_json: str = ""
    collected_content: str = ""
    current_block_type: str | None = None  # "tool_use", "thinking", or "text"
    had_tool_use: bool = False  # tracks whether any tool was invoked
    detected_files: list[tuple[str, str]] = []  # (path, display_name)

    # --- WebSocket keepalive for Azure Container Apps ---
    # Azure's ingress proxy drops idle WebSocket connections after 4 min.
    # During long SDK operations (thinking, tool chains) no data may flow
    # for minutes.  This task sends a tiny message update every
    # KEEPALIVE_INTERVAL seconds to reset the idle timer.
    async def _keepalive(msg: cl.Message) -> None:
        """Periodically touch the parent message to keep the WS alive."""
        try:
            while True:
                await asyncio.sleep(KEEPALIVE_INTERVAL)
                await msg.update()
        except asyncio.CancelledError:
            pass

    keepalive_task = asyncio.create_task(_keepalive(parent_msg))

    try:
        async with asyncio.timeout(QUERY_TIMEOUT):
            async for sdk_msg in client.receive_response():

                # ── SystemMessage (MCP init status) ──
                if isinstance(sdk_msg, SystemMessage):
                    subtype = getattr(sdk_msg, "subtype", None)
                    if subtype == "init":
                        data = getattr(sdk_msg, "data", {})
                        servers = data.get("mcp_servers", [])
                        # Only warn about servers our app
                        # configured — ignore user-level ones
                        # (e.g. claude.ai Google Calendar)
                        app_servers = load_mcp_servers(
                            MCP_JSON_PATH,
                        )
                        failed = [
                            s
                            for s in servers
                            if (
                                s.get("status") != "connected"
                                and s.get("name") in app_servers
                            )
                        ]
                        if failed:
                            names = [s.get("name", "?") for s in failed]
                            logging.warning(
                                "MCP server(s) failed: %s",
                                names,
                            )
                            print(
                                "[APP WARN] MCP failed: " f"{names}",
                                flush=True,
                            )
                    continue

                # ── AssistantMessage (thinking + tool_use blocks) ──
                if isinstance(sdk_msg, AssistantMessage):
                    for block in sdk_msg.content:
                        if isinstance(block, ThinkingBlock):
                            # Intermediate-turn thinking (StreamEvent
                            # only fires for the final turn)
                            if thinking_step is not None:
                                await thinking_step.update()
                            thinking_step = cl.Step(
                                name="Thinking\u2026",
                                type="llm",
                                parent_id=parent_msg.id,
                            )
                            thinking_step.output = block.thinking
                            await thinking_step.send()
                            await thinking_step.update()
                            thinking_step = None
                        elif isinstance(block, ToolUseBlock):
                            # Skip SDK-internal tools (ToolSearch)
                            if block.name == "ToolSearch":
                                continue
                            tool_names[block.id] = block.name
                            had_tool_use = True
                            # Detect .pdf/.pptx files from Write calls
                            fp = _detect_file_path(block.name, block.input)
                            if fp:
                                detected_files.append((fp, Path(fp).name))
                            pretty = _prettify_tool_name(block.name)
                            call_step = cl.Step(
                                name=f"{pretty} call",
                                type="tool",
                                parent_id=parent_msg.id,
                            )
                            await call_step.send()
                            inp = _format_tool_input(
                                block.name,
                                block.input,
                            )
                            call_step.output = f"Tool: {pretty}" + (
                                f"\n```\n{inp}\n```" if inp else ""
                            )
                            await call_step.update()
                    continue

                # ── StreamEvent ─────────────────────────
                if isinstance(sdk_msg, StreamEvent):
                    ev = sdk_msg.event
                    ev_type = ev.get("type")

                    if ev_type == "content_block_start":
                        cb = ev.get("content_block", {})
                        block_type = cb.get("type")
                        current_block_type = block_type

                        if block_type == "thinking":
                            # Finalize previous thinking step if any
                            if thinking_step is not None:
                                await thinking_step.update()
                            thinking_step = cl.Step(
                                name="Thinking\u2026",
                                type="llm",
                                parent_id=parent_msg.id,
                            )
                            thinking_step.output = ""
                            await thinking_step.send()

                        elif block_type == "tool_use":
                            # Finalize thinking before showing tools
                            if thinking_step is not None:
                                await thinking_step.update()
                                thinking_step = None
                            had_tool_use = True
                            current_tool_name = cb.get("name", "tool")
                            tid = cb.get("id", "")
                            if tid:
                                tool_names[tid] = current_tool_name
                            tool_input_json = ""
                            pretty_name = _prettify_tool_name(current_tool_name)
                            tool_step = cl.Step(
                                name=f"{pretty_name} call",
                                type="tool",
                                parent_id=parent_msg.id,
                            )
                            await tool_step.send()
                            tool_step.output = f"Tool: {pretty_name}" "\nInputs: "
                            await tool_step.update()

                        elif block_type == "text":
                            # Finalize thinking before showing text
                            if thinking_step is not None:
                                await thinking_step.update()
                                thinking_step = None
                            # If we've already had tool calls, the
                            # previous answer_msg was intermediate —
                            # finalize it and create a fresh one so
                            # the final answer appears below steps.
                            if answer_msg is not None and had_tool_use:
                                await answer_msg.update()
                                answer_msg = None

                    elif ev_type == "content_block_delta":
                        delta = ev.get("delta", {})
                        dt = delta.get("type")

                        if dt == "thinking_delta" and thinking_step is not None:
                            thinking_text = delta.get("thinking", "")
                            thinking_step.output += thinking_text
                            await thinking_step.stream_token(thinking_text)

                        elif dt == "input_json_delta" and tool_step is not None:
                            pj = delta.get("partial_json", "")
                            tool_input_json += pj
                            pretty = _prettify_tool_name(current_tool_name or "tool")
                            tool_step.output = (
                                f"Tool: {pretty}"
                                f"\n```\nInputs: {tool_input_json}\n```"
                            )
                            await tool_step.update()

                        elif dt == "text_delta":
                            txt = delta.get("text", "")
                            collected_content += txt
                            # Lazily create answer_msg so it appears
                            # after all previously-sent steps.
                            if answer_msg is None:
                                answer_msg = cl.Message(content="")
                                await answer_msg.send()
                            await answer_msg.stream_token(txt)

                    elif ev_type == "content_block_stop":
                        if (
                            current_block_type == "thinking"
                            and thinking_step is not None
                        ):
                            await thinking_step.update()
                            thinking_step = None
                        elif current_block_type == "tool_use" and tool_step is not None:
                            await tool_step.update()
                            tool_step = None
                        current_block_type = None

                # ── Tool-result UserMessage (T018) ──────
                elif (
                    isinstance(sdk_msg, UserMessage)
                    and sdk_msg.tool_use_result is not None
                ):
                    # The SDK yields UserMessages for:
                    #   1. ToolSearch results (has "matches" key)
                    #   2. "Tool loaded." confirmations
                    #   3. Actual tool data results
                    # We skip (1) and (2), show only (3).

                    tur = sdk_msg.tool_use_result
                    if isinstance(tur, dict) and "matches" in tur:
                        continue

                    # Skip "Tool loaded." confirmations
                    if isinstance(sdk_msg.content, list):
                        for block in sdk_msg.content:
                            if (
                                isinstance(block, TextBlock)
                                and block.text == "Tool loaded."
                            ):
                                break
                        else:
                            block = None  # no break
                        if isinstance(block, TextBlock):
                            continue

                    # --- Actual tool result ---
                    # Detect .pdf/.pptx paths in tool result text
                    rt_text = _extract_tool_result_text(sdk_msg)
                    for fp in _detect_file_paths_in_text(rt_text):
                        detected_files.append((fp, Path(fp).name))

                    tool_id = ""
                    if isinstance(sdk_msg.content, list):
                        for block in sdk_msg.content:
                            if isinstance(block, ToolResultBlock) and block.tool_use_id:
                                tool_id = block.tool_use_id
                                break
                    rname = tool_names.get(tool_id, "tool")
                    pretty = _prettify_tool_name(rname)

                    is_err = _is_tool_result_error(sdk_msg)
                    result_step = cl.Step(
                        name=f"{pretty} result",
                        type="tool",
                        parent_id=parent_msg.id,
                    )
                    await result_step.send()

                    if is_err:
                        err_text = _extract_tool_result_text(sdk_msg)
                        if len(err_text) > 500:
                            err_text = err_text[:500] + "\u2026 [truncated]"
                        result_step.output = (
                            f"[chatbot] {pretty} returned"
                            " an error \u2014 proceeding"
                            f" with available data.\n\n```\n{err_text}\n```"
                        )
                    else:
                        rt = _extract_tool_result_text(sdk_msg)
                        if len(rt) > 500:
                            rt = rt[:500] + "\u2026 [truncated]"
                        result_step.output = f"```\n{rt}\n```"
                    await result_step.update()

                # ── ResultMessage (T013) ────────────────
                elif isinstance(sdk_msg, ResultMessage):
                    # Capture session ID for recovery
                    sid = getattr(sdk_msg, "session_id", None)
                    if sid:
                        cl.user_session.set(
                            "sdk_session_id",
                            sid,
                        )

                    # Check for error subtypes
                    subtype = getattr(
                        sdk_msg,
                        "subtype",
                        "success",
                    )
                    if subtype == "error_max_turns":
                        logging.warning(
                            "Agent hit max turn limit",
                        )
                        await cl.Message(
                            content=(
                                "[chatbot] The agent ran"
                                " out of turns. Try a"
                                " simpler query."
                            ),
                        ).send()
                    elif subtype == "error_max_budget_usd":
                        logging.warning(
                            "Agent exceeded budget",
                        )
                        await cl.Message(
                            content=(
                                "[chatbot] The agent" " exceeded its budget" " limit."
                            ),
                        ).send()
                    elif subtype == "error_during_execution":
                        logging.error(
                            "Agent execution error",
                        )

                    # Log token usage
                    usage = getattr(sdk_msg, "usage", None)
                    cost = getattr(sdk_msg, "total_cost_usd", None)
                    dur = getattr(sdk_msg, "duration_ms", None)
                    turns = getattr(sdk_msg, "num_turns", None)
                    if usage:
                        logging.info(
                            "[TOKENS] %s cost=$%.4f duration=%dms turns=%d",
                            usage,
                            cost or 0,
                            dur or 0,
                            turns or 0,
                        )
                        print(
                            f"[APP TOKENS] {usage} "
                            f"cost=${cost or 0:.4f} "
                            f"duration={dur or 0}ms "
                            f"turns={turns or 0}",
                            flush=True,
                        )

                    # Fallback: if no text was streamed,
                    # use ResultMessage.result
                    if sdk_msg.result and not collected_content.strip():
                        collected_content = sdk_msg.result
                        if answer_msg is None:
                            answer_msg = cl.Message(content="")
                            await answer_msg.send()
                        answer_msg.content = collected_content

                    # Finalize both messages
                    if answer_msg is not None:
                        await answer_msg.update()
                    await parent_msg.update()

                    # --- Attach detected .pdf/.pptx files (T008) ---
                    seen_paths: set[str] = set()
                    for fpath, display_name in detected_files:
                        if fpath in seen_paths:
                            continue
                        seen_paths.add(fpath)
                        if Path(fpath).is_file():
                            file_elem = cl.File(
                                name=display_name,
                                path=fpath,
                                display="inline",
                            )
                            await cl.Message(
                                content=f"Download: {display_name}",
                                elements=[file_elem],
                            ).send()

    except asyncio.TimeoutError:
        logging.error("Agent query timed out after %ds", QUERY_TIMEOUT)
        print(f"[APP ERROR] Agent query timed out after {QUERY_TIMEOUT}s", flush=True)
        await cl.Message(content=ERROR_TIMEOUT).send()
        return

    except (
        anthropic.APIStatusError,
        anthropic.APIConnectionError,
    ) as exc:
        logging.error("Anthropic API error: %s: %s", type(exc).__name__, exc)
        print(
            f"[APP ERROR] Anthropic API: {type(exc).__name__}: {exc}",
            flush=True,
        )
        await cl.Message(content=ERROR_SERVICE_UNAVAILABLE).send()
        return

    except Exception as exc:
        import traceback

        tb_str = traceback.format_exc()
        logging.error("Agent query failed: %s: %s\n%s", type(exc).__name__, exc, tb_str)
        # Print to stdout so Azure Container Apps captures it
        print(f"[APP ERROR] {type(exc).__name__}: {exc}\n{tb_str}", flush=True)
        # Show error details to user for debugging
        err_detail = f"{type(exc).__name__}: {exc}"
        if len(err_detail) > 500:
            err_detail = err_detail[:500] + "…"
        await cl.Message(
            content=f"{ERROR_GENERIC}\n\n**Error details:** `{err_detail}`"
        ).send()
        return

    finally:
        keepalive_task.cancel()
        # Finalize thinking step if still open at end of
        # stream (e.g. interrupted mid-thinking)
        if thinking_step is not None:
            await thinking_step.update()

    # Handle char_warning and fallback for empty stream
    if collected_content.strip():
        if char_warning:
            note = (
                "\n\n_Note: your message was very long"
                " (\u2265\u202f4\u202f000 characters)."
                " Consider shortening it for"
                " best results._"
            )
            collected_content += note
            # Send as separate message since
            # streaming already completed
            await cl.Message(content=note).send()
    else:
        # T020: empty final answer
        await cl.Message(content=ERROR_MALFORMED_RESPONSE).send()
        return
