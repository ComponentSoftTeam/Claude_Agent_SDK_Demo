import os

import pytest
from dotenv import load_dotenv

load_dotenv()  # Load .env before any fixture runs


@pytest.fixture(scope="session")
def anthropic_api_key() -> str:
    """Skip LLM-dependent tests when ANTHROPIC_API_KEY is absent."""
    key = os.getenv("ANTHROPIC_API_KEY")
    if not key:
        pytest.skip("ANTHROPIC_API_KEY not set — skipping @pytest.mark.llm test")
    return key


@pytest.fixture(scope="session")
def ms365_credentials() -> dict:
    """Skip MS365-dependent tests when any MS365 credential is absent."""
    required = [
        "MS365_MCP_TENANT_ID",
        "MS365_MCP_CLIENT_ID",
        "MS365_MCP_CLIENT_SECRET",
        "MS365_MCP_TARGET_USER",
    ]
    missing = [v for v in required if not os.getenv(v)]
    if missing:
        pytest.skip(
            f"MS365 credentials not set ({', '.join(missing)}) "
            f"— skipping @pytest.mark.ms365 test"
        )
    return {v: os.getenv(v) for v in required}
