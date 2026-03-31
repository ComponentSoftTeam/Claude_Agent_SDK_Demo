"""Unit tests for Microsoft Entra authentication (004-entra-auth).

Tests cover:
- T004-T010: AuthConfig validation and OAuth env var mapping
- T017-T018: OAuth callback handler
"""

import os
from unittest.mock import MagicMock

import pytest

from src.auth.config import AuthConfig, set_oauth_env_vars, validate_auth_env

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

ENV_TENANT = "AUTH_MICROSOFT_ENTRA_ID_TENANT_ID"
ENV_CLIENT_ID = "AUTH_MICROSOFT_ENTRA_ID_ID"
ENV_CLIENT_SECRET = "AUTH_MICROSOFT_ENTRA_ID_SECRET"

ALL_AUTH_VARS = [ENV_TENANT, ENV_CLIENT_ID, ENV_CLIENT_SECRET]
OAUTH_VARS = [
    "OAUTH_AZURE_AD_CLIENT_ID",
    "OAUTH_AZURE_AD_CLIENT_SECRET",
    "OAUTH_AZURE_AD_TENANT_ID",
    "OAUTH_AZURE_AD_ENABLE_SINGLE_TENANT",
]


@pytest.fixture(autouse=True)
def _clean_env(monkeypatch):
    """Remove all auth-related env vars before each test."""
    for var in ALL_AUTH_VARS + OAUTH_VARS:
        monkeypatch.delenv(var, raising=False)


def _set_valid_env(monkeypatch):
    """Set all three AUTH_MICROSOFT_ENTRA_ID_* vars to valid values."""
    monkeypatch.setenv(ENV_TENANT, "tenant-123")
    monkeypatch.setenv(ENV_CLIENT_ID, "client-456")
    monkeypatch.setenv(ENV_CLIENT_SECRET, "secret-789")


# ---------------------------------------------------------------------------
# T004: Valid env → AuthConfig returned
# ---------------------------------------------------------------------------


def test_auth_config_valid_env(monkeypatch):
    _set_valid_env(monkeypatch)
    config = validate_auth_env()
    assert isinstance(config, AuthConfig)
    assert config.tenant_id == "tenant-123"
    assert config.client_id == "client-456"
    assert config.client_secret == "secret-789"


# ---------------------------------------------------------------------------
# T005: Missing TENANT_ID → SystemExit naming the var
# ---------------------------------------------------------------------------


def test_auth_config_missing_tenant_id(monkeypatch):
    monkeypatch.setenv(ENV_CLIENT_ID, "client-456")
    monkeypatch.setenv(ENV_CLIENT_SECRET, "secret-789")
    with pytest.raises(SystemExit) as exc_info:
        validate_auth_env()
    assert ENV_TENANT in str(exc_info.value)


# ---------------------------------------------------------------------------
# T006: Missing CLIENT_ID → SystemExit naming the var
# ---------------------------------------------------------------------------


def test_auth_config_missing_client_id(monkeypatch):
    monkeypatch.setenv(ENV_TENANT, "tenant-123")
    monkeypatch.setenv(ENV_CLIENT_SECRET, "secret-789")
    with pytest.raises(SystemExit) as exc_info:
        validate_auth_env()
    assert ENV_CLIENT_ID in str(exc_info.value)


# ---------------------------------------------------------------------------
# T007: Missing CLIENT_SECRET → SystemExit naming the var
# ---------------------------------------------------------------------------


def test_auth_config_missing_client_secret(monkeypatch):
    monkeypatch.setenv(ENV_TENANT, "tenant-123")
    monkeypatch.setenv(ENV_CLIENT_ID, "client-456")
    with pytest.raises(SystemExit) as exc_info:
        validate_auth_env()
    assert ENV_CLIENT_SECRET in str(exc_info.value)


# ---------------------------------------------------------------------------
# T008: Whitespace-only value → SystemExit
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("var", ALL_AUTH_VARS)
def test_auth_config_whitespace_only(monkeypatch, var):
    _set_valid_env(monkeypatch)
    monkeypatch.setenv(var, "   ")
    with pytest.raises(SystemExit):
        validate_auth_env()


# ---------------------------------------------------------------------------
# T009: Multiple missing → error names both
# ---------------------------------------------------------------------------


def test_auth_config_multiple_missing(monkeypatch):
    monkeypatch.setenv(ENV_CLIENT_SECRET, "secret-789")
    # TENANT_ID and CLIENT_ID are both missing
    with pytest.raises(SystemExit) as exc_info:
        validate_auth_env()
    msg = str(exc_info.value)
    assert ENV_TENANT in msg
    assert ENV_CLIENT_ID in msg


# ---------------------------------------------------------------------------
# T010: set_oauth_env_vars maps correctly
# ---------------------------------------------------------------------------


def test_set_oauth_env_vars(monkeypatch):
    config = AuthConfig(
        tenant_id="t-id",
        client_id="c-id",
        client_secret="c-secret",
    )
    set_oauth_env_vars(config)
    assert os.environ["OAUTH_AZURE_AD_CLIENT_ID"] == "c-id"
    assert os.environ["OAUTH_AZURE_AD_CLIENT_SECRET"] == "c-secret"
    assert os.environ["OAUTH_AZURE_AD_TENANT_ID"] == "t-id"
    assert os.environ["OAUTH_AZURE_AD_ENABLE_SINGLE_TENANT"] == "true"


# ---------------------------------------------------------------------------
# T017: oauth_callback with azure-ad → returns default_user
# ---------------------------------------------------------------------------


def test_oauth_callback_azure_ad_returns_user(monkeypatch):
    # Set valid env vars so src.app module-level auth init succeeds
    _set_valid_env(monkeypatch)
    from src.app import oauth_callback

    default_user = MagicMock()
    result = oauth_callback("azure-ad", "token", {}, default_user)
    assert result is default_user


# ---------------------------------------------------------------------------
# T018: oauth_callback with unknown provider → returns None
# ---------------------------------------------------------------------------


def test_oauth_callback_unknown_provider_returns_none(monkeypatch):
    _set_valid_env(monkeypatch)
    from src.app import oauth_callback

    default_user = MagicMock()
    result = oauth_callback("github", "token", {}, default_user)
    assert result is None
