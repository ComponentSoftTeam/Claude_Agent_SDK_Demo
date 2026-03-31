"""Microsoft Entra authentication configuration (004-entra-auth)."""

try:
    from src.auth.config import AuthConfig, set_oauth_env_vars, validate_auth_env
except ModuleNotFoundError:
    from auth.config import (  # type: ignore[no-redef]
        AuthConfig,
        set_oauth_env_vars,
        validate_auth_env,
    )

__all__ = ["AuthConfig", "set_oauth_env_vars", "validate_auth_env"]
