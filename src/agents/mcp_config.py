"""MCP server configuration for the Agent SDK chatbot (003-agent-sdk-mcp).

Loads server definitions from .mcp.json (single source of truth) and defines
the explicit read-only tool allowlist per research.md Decision 5 and 6.

EODHD financial data is accessed via the CLI script
.claude/skills/company_data/scripts/eodhd_data.py (invoked via Bash),
not as an MCP server.

MSSQL database is accessed via the CLI script
.claude/skills/company_data/scripts/mssql_data.py (invoked via Bash),
not as an MCP server.
"""

from pathlib import Path

from claude_agent_sdk.types import McpStdioServerConfig

# ---------------------------------------------------------------------------
# Server loading (T003)
# ---------------------------------------------------------------------------

_SERVERS_TO_INCLUDE: set[str] = set()  # No MCP servers currently needed
_SUPPORTED_FIELDS = {"type", "command", "args", "env", "cwd"}


def load_mcp_servers(mcp_json_path: Path) -> dict[str, McpStdioServerConfig]:
    """Load MCP server configs from .mcp.json.

    Strips fields unsupported by McpStdioServerConfig: disabled, disabledTools,
    autoApprove, gallery, version, and any other unknown fields.

    Args:
        mcp_json_path: Path to the .mcp.json file.

    Returns:
        Dict mapping server name to a clean McpStdioServerConfig TypedDict.
    """
    if not _SERVERS_TO_INCLUDE:
        return {}
    import json

    raw = json.loads(mcp_json_path.read_text(encoding="utf-8"))
    all_servers: dict = raw.get("mcpServers", {})
    result: dict[str, McpStdioServerConfig] = {}
    for name in _SERVERS_TO_INCLUDE:
        if name in all_servers:
            server = all_servers[name]
            filtered = {k: v for k, v in server.items() if k in _SUPPORTED_FIELDS}
            result[name] = filtered  # type: ignore[assignment]
    return result


# ---------------------------------------------------------------------------
# Read-only tool allowlist (T004)
# See research.md Decision 6 for rationale.
# ---------------------------------------------------------------------------

ALLOWED_TOOLS: list[str] = [
    # built-in Claude Code CLI tools
    "WebSearch",
    "WebFetch",
    "Read",  # needed to read back oversized tool results saved to files
    "Grep",  # needed to search within oversized tool results saved to files
    "Glob",  # needed for file pattern searches during research
    "Bash",  # needed for shell commands during research (curl, data processing)
    "Write",  # needed to write temporary report/data files
    "Agent",  # needed to spawn subagents for parallel research tasks
    # eodhd — uses .claude/skills/company_data/scripts/eodhd_data.py via Bash
    # mssql — uses .claude/skills/company_data/scripts/mssql_data.py via Bash
]
