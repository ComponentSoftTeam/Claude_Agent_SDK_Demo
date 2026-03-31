import pytest


@pytest.mark.llm
def test_llm_credential_accessible(anthropic_api_key: str):
    assert isinstance(anthropic_api_key, str) and len(anthropic_api_key) > 0


@pytest.mark.ms365
def test_ms365_credentials_accessible(ms365_credentials: dict):
    required = [
        "MS365_MCP_TENANT_ID",
        "MS365_MCP_CLIENT_ID",
        "MS365_MCP_CLIENT_SECRET",
        "MS365_MCP_TARGET_USER",
    ]
    assert all(key in ms365_credentials for key in required)
    assert all(ms365_credentials[key] for key in required)


def assert_model_output_non_empty(result: str) -> None:
    """Helper: assert model returned a non-empty string."""
    assert len(result) > 0, f"Model returned: {result}"
