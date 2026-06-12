"""Entra ID environment variable validation and OAuth mapping (004-entra-auth)."""

import os

from pydantic import BaseModel

# Source env var names (project convention)
_ENV_TENANT = "AUTH_MICROSOFT_ENTRA_ID_TENANT_ID"
_ENV_CLIENT_ID = "AUTH_MICROSOFT_ENTRA_ID_ID"
_ENV_CLIENT_SECRET = "AUTH_MICROSOFT_ENTRA_ID_SECRET"

_REQUIRED_VARS = [_ENV_TENANT, _ENV_CLIENT_ID, _ENV_CLIENT_SECRET]


class AuthConfig(BaseModel):
    """Validated Entra ID credentials loaded from environment."""

    tenant_id: str
    client_id: str
    client_secret: str


def validate_auth_env() -> AuthConfig | None:
    """Read and validate AUTH_MICROSOFT_ENTRA_ID_* env vars.

    Returns AuthConfig on success, or None if any vars are missing
    (auth will be disabled — Chainlit runs without OAuth).
    """
    missing: list[str] = []
    for var in _REQUIRED_VARS:
        val = os.environ.get(var, "")
        if not val.strip():
            missing.append(var)

    if missing:
        print(f"[auth] Auth disabled — missing env vars: {', '.join(missing)}")
        return None

    return AuthConfig(
        tenant_id=os.environ[_ENV_TENANT].strip(),
        client_id=os.environ[_ENV_CLIENT_ID].strip(),
        client_secret=os.environ[_ENV_CLIENT_SECRET].strip(),
    )


def set_oauth_env_vars(config: AuthConfig | None) -> None:
    """Map AuthConfig to Chainlit's OAUTH_AZURE_AD_* env vars.

    If config is None (auth disabled), no env vars are set and Chainlit
    runs without OAuth — useful for local development and testing.
    """
    if config is None:
        return
    os.environ["OAUTH_AZURE_AD_CLIENT_ID"] = config.client_id
    os.environ["OAUTH_AZURE_AD_CLIENT_SECRET"] = config.client_secret
    os.environ["OAUTH_AZURE_AD_TENANT_ID"] = config.tenant_id
    os.environ["OAUTH_AZURE_AD_ENABLE_SINGLE_TENANT"] = "true"
