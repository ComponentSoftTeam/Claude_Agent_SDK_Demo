"""Pydantic v2 models for the chatbot (002 foundation + 003 agent session)."""

from typing import Literal

from pydantic import BaseModel, field_validator


class MessageTurn(BaseModel):
    """A single turn in the conversation (user or assistant)."""

    role: Literal["user", "assistant"]
    content: str
    turn_index: int

    @field_validator("content")
    @classmethod
    def content_must_not_be_blank(cls, v: str) -> str:
        stripped = v.strip()
        if not stripped:
            raise ValueError("content must not be empty or whitespace-only")
        return stripped

    @field_validator("turn_index")
    @classmethod
    def turn_index_must_be_non_negative(cls, v: int) -> int:
        if v < 0:
            raise ValueError("turn_index must be >= 0")
        return v


class ChatResponse(BaseModel):
    """Structured output of a completed assistant turn."""

    content: str
    role: Literal["assistant"]
    turn_index: int
    is_truncated: bool = False

    @field_validator("content")
    @classmethod
    def content_must_not_be_blank(cls, v: str) -> str:
        stripped = v.strip()
        if not stripped:
            raise ValueError("content must not be empty or whitespace-only")
        return stripped


class AgentSession(BaseModel):
    """Per-tab agent session state (003-agent-sdk-mcp).

    Stored in cl.user_session per Chainlit tab. The system_prompt is loaded
    once at on_chat_start. sdk_session_id is captured from ResultMessage and
    passed as resume= on subsequent turns; cleared on error/timeout.
    """

    system_prompt: str
    sdk_session_id: str | None = None

    @field_validator("system_prompt")
    @classmethod
    def prompt_must_not_be_blank(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("system_prompt must not be empty")
        return v
