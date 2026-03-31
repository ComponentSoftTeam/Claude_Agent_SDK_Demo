"""Unit tests for 003-agent-sdk-mcp.

TDD approach: written RED first (before implementation), then GREEN after.

Covers (T301-T306):
- load_mcp_servers (T301)
- ALLOWED_TOOLS (T302)
- AgentSession model (T303)
- load_company_data_skill (T304)
- build_full_system_prompt (T305)
- validate_message (T306 — regression for existing behaviour)
"""

import json

import pytest
from pydantic import ValidationError

# ---------------------------------------------------------------------------
# T301: load_mcp_servers
# ---------------------------------------------------------------------------


class TestLoadMcpServers:
    def test_returns_exactly_three_servers(self, tmp_path):
        from src.agents.mcp_config import load_mcp_servers

        mcp_json = {
            "mcpServers": {
                "eodhd": {"command": "python3", "args": ["server.py"]},
                "ms365": {"command": "node", "args": ["index.js"]},
                "mssql": {"command": "bash", "args": ["run.sh"]},
                "playwright": {"command": "npx", "args": ["@playwright/mcp"]},
            }
        }
        p = tmp_path / ".mcp.json"
        p.write_text(json.dumps(mcp_json), encoding="utf-8")

        result = load_mcp_servers(p)
        assert set(result.keys()) == {"eodhd", "ms365", "mssql"}

    def test_strips_disabled_field(self, tmp_path):
        from src.agents.mcp_config import load_mcp_servers

        mcp_json = {
            "mcpServers": {
                "eodhd": {
                    "command": "python3",
                    "args": ["server.py"],
                    "disabled": False,
                    "disabledTools": ["tool_a"],
                    "autoApprove": ["tool_b"],
                    "gallery": "https://example.com",
                },
                "ms365": {"command": "node", "args": []},
                "mssql": {"command": "bash", "args": []},
            }
        }
        p = tmp_path / ".mcp.json"
        p.write_text(json.dumps(mcp_json), encoding="utf-8")

        result = load_mcp_servers(p)
        eodhd = result["eodhd"]
        assert "disabled" not in eodhd
        assert "disabledTools" not in eodhd
        assert "autoApprove" not in eodhd
        assert "gallery" not in eodhd

    def test_retains_command_and_args(self, tmp_path):
        from src.agents.mcp_config import load_mcp_servers

        mcp_json = {
            "mcpServers": {
                "eodhd": {"command": "python3", "args": ["server.py"]},
                "ms365": {"command": "node", "args": ["index.js", "--org-mode"]},
                "mssql": {"command": "bash", "args": ["run.sh"]},
            }
        }
        p = tmp_path / ".mcp.json"
        p.write_text(json.dumps(mcp_json), encoding="utf-8")

        result = load_mcp_servers(p)
        assert result["eodhd"]["command"] == "python3"
        assert result["ms365"]["args"] == ["index.js", "--org-mode"]


# ---------------------------------------------------------------------------
# T302: ALLOWED_TOOLS
# ---------------------------------------------------------------------------


class TestAllowedTools:
    def test_is_non_empty(self):
        from src.agents.mcp_config import ALLOWED_TOOLS

        assert len(ALLOWED_TOOLS) > 0

    def test_all_entries_match_allowed_pattern(self):
        from src.agents.mcp_config import ALLOWED_TOOLS

        # Built-in CLI tools (WebSearch, WebFetch) are also
        # valid entries alongside mcp__ tools.
        builtin_tools = {"WebSearch", "WebFetch"}
        for tool in ALLOWED_TOOLS:
            assert (
                tool.startswith("mcp__") or tool in builtin_tools
            ), f"{tool!r} is not an MCP or known built-in tool"

    def test_no_write_tools_included(self):
        from src.agents.mcp_config import ALLOWED_TOOLS

        write_patterns = [
            "write_query",
            "create_table",
            "drop_table",
            "alter_table",
            "append_insight",
            "send-mail",
            "create-draft",
            "delete-",
            "update-",
            "move-",
            "forward-",
            "reply-",
            "upload-",
            "create-todo",
            "create-planner",
            "create-calendar",
            "create-onenote",
            "send-channel",
            "send-chat",
        ]
        for tool in ALLOWED_TOOLS:
            for pattern in write_patterns:
                assert (
                    pattern not in tool
                ), f"Tool {tool!r} looks like a write tool (contains {pattern!r})"

    def test_covers_all_three_mcp_servers(self):
        from src.agents.mcp_config import ALLOWED_TOOLS

        has_eodhd = any("eodhd" in t for t in ALLOWED_TOOLS)
        has_ms365 = any("ms365" in t for t in ALLOWED_TOOLS)
        has_mssql = any("mssql" in t for t in ALLOWED_TOOLS)
        assert has_eodhd, "No eodhd tools in ALLOWED_TOOLS"
        assert has_ms365, "No ms365 tools in ALLOWED_TOOLS"
        assert has_mssql, "No mssql tools in ALLOWED_TOOLS"


# ---------------------------------------------------------------------------
# T303: AgentSession
# ---------------------------------------------------------------------------


class TestAgentSession:
    def test_constructs_with_valid_system_prompt(self):
        from src.models.chat import AgentSession

        session = AgentSession(system_prompt="You are helpful.")
        assert session.system_prompt == "You are helpful."
        assert session.sdk_session_id is None

    def test_sdk_session_id_can_be_set(self):
        from src.models.chat import AgentSession

        session = AgentSession(
            system_prompt="You are helpful.", sdk_session_id="session-abc"
        )
        assert session.sdk_session_id == "session-abc"

    def test_blank_system_prompt_raises_validation_error(self):
        from src.models.chat import AgentSession

        with pytest.raises(ValidationError):
            AgentSession(system_prompt="")

    def test_whitespace_only_system_prompt_raises_validation_error(self):
        from src.models.chat import AgentSession

        with pytest.raises(ValidationError):
            AgentSession(system_prompt="   \t\n")

    def test_two_sessions_are_independent(self):
        from src.models.chat import AgentSession

        s1 = AgentSession(system_prompt="Prompt A")
        s2 = AgentSession(system_prompt="Prompt B")
        s1.sdk_session_id = "session-1"
        assert s2.sdk_session_id is None


# ---------------------------------------------------------------------------
# T304: load_skill
# ---------------------------------------------------------------------------


class TestLoadSkill:
    def test_returns_non_empty_string(self):
        from src.prompts import load_skill

        skill = load_skill("company_data")
        assert isinstance(skill, str)
        assert len(skill.strip()) > 0

    def test_raises_file_not_found_when_missing(self):
        from src.prompts import load_skill

        with pytest.raises(FileNotFoundError):
            load_skill("nonexistent_skill_xyz")

    def test_returns_same_content_each_call(self):
        from src.prompts import load_skill

        assert load_skill("company_data") == load_skill("company_data")


# ---------------------------------------------------------------------------
# T305: build_full_system_prompt
# ---------------------------------------------------------------------------


class TestBuildFullSystemPrompt:
    def test_contains_separator_with_skills(self):
        from src.prompts import build_full_system_prompt

        result = build_full_system_prompt(["company_data"])
        assert "---" in result

    def test_no_separator_without_skills(self):
        from src.prompts import build_full_system_prompt, load_system_prompt

        result = build_full_system_prompt()
        assert result == load_system_prompt()

    def test_contains_base_prompt_content(self):
        from src.prompts import build_full_system_prompt, load_system_prompt

        result = build_full_system_prompt(["company_data"])
        base = load_system_prompt()
        assert base in result

    def test_contains_skill_content(self):
        from src.prompts import build_full_system_prompt, load_skill

        result = build_full_system_prompt(["company_data"])
        skill = load_skill("company_data")
        assert skill in result

    def test_base_prompt_comes_before_skill(self):
        from src.prompts import build_full_system_prompt, load_system_prompt

        result = build_full_system_prompt(["company_data"])
        base = load_system_prompt()
        # The base prompt text should appear before the skill separator
        separator_pos = result.find("---")
        base_pos = result.find(base[:30])
        assert base_pos < separator_pos


# ---------------------------------------------------------------------------
# T306: validate_message (regression — existing behaviour)
# ---------------------------------------------------------------------------


class TestValidateMessage:
    def test_empty_string_is_invalid(self):
        from src.app import validate_message

        result = validate_message("")
        assert result["valid"] is False

    def test_whitespace_only_is_invalid(self):
        from src.app import validate_message

        result = validate_message("   \t\n")
        assert result["valid"] is False

    def test_normal_message_is_valid(self):
        from src.app import validate_message

        result = validate_message("What is the share price of Apple?")
        assert result["valid"] is True
        assert result["char_warning"] is False

    def test_char_warning_true_at_4000(self):
        from src.app import validate_message

        result = validate_message("x" * 4000)
        assert result["valid"] is True
        assert result["char_warning"] is True

    def test_char_warning_false_below_4000(self):
        from src.app import validate_message

        result = validate_message("x" * 3999)
        assert result["valid"] is True
        assert result["char_warning"] is False
