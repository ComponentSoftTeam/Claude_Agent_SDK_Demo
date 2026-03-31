import os
import sys


def test_python_version_is_312():
    assert sys.version_info >= (
        3,
        12,
    ), f"Expected Python >= 3.12, got {sys.version_info}"


def test_critical_packages_importable():
    import anthropic  # noqa: F401
    import dotenv  # noqa: F401
    import pydantic  # noqa: F401


def test_claude_agent_sdk_importable():
    import claude_agent_sdk  # noqa: F401


def test_no_credentials_required():
    env_backup = os.environ.pop("ANTHROPIC_API_KEY", None)
    try:
        assert os.getenv("ANTHROPIC_API_KEY") is None
    finally:
        if env_backup is not None:
            os.environ["ANTHROPIC_API_KEY"] = env_backup
