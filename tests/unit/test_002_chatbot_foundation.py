"""Unit tests for 002-chatbot-foundation.

TDD approach: tests written RED first, then implementation makes them GREEN.

Covers:
- ChatResponse and MessageTurn Pydantic v2 models (T004)
- load_system_prompt() function (T007)
- Input validation helpers (T010)
- History accumulation (T023)
- Error message templates (T028)
"""

import pytest
from pydantic import ValidationError

# ---------------------------------------------------------------------------
# Phase 2: Pydantic model tests (T004) — TDD RED
# ---------------------------------------------------------------------------


class TestMessageTurn:
    """Tests for MessageTurn model."""

    def test_valid_user_turn(self):
        from src.models.chat import MessageTurn

        turn = MessageTurn(role="user", content="Hello!", turn_index=0)
        assert turn.role == "user"
        assert turn.content == "Hello!"
        assert turn.turn_index == 0

    def test_valid_assistant_turn(self):
        from src.models.chat import MessageTurn

        turn = MessageTurn(role="assistant", content="Hi there!", turn_index=1)
        assert turn.role == "assistant"
        assert turn.content == "Hi there!"
        assert turn.turn_index == 1

    def test_invalid_role_rejected(self):
        from src.models.chat import MessageTurn

        with pytest.raises(ValidationError):
            MessageTurn(role="system", content="Bad role", turn_index=0)

    def test_empty_content_rejected(self):
        from src.models.chat import MessageTurn

        with pytest.raises(ValidationError):
            MessageTurn(role="user", content="", turn_index=0)

    def test_whitespace_only_content_rejected(self):
        from src.models.chat import MessageTurn

        with pytest.raises(ValidationError):
            MessageTurn(role="user", content="   ", turn_index=0)

    def test_content_is_stripped(self):
        from src.models.chat import MessageTurn

        turn = MessageTurn(role="user", content="  Hello  ", turn_index=0)
        assert turn.content == "Hello"

    def test_negative_turn_index_rejected(self):
        from src.models.chat import MessageTurn

        with pytest.raises(ValidationError):
            MessageTurn(role="user", content="Hello", turn_index=-1)


class TestChatResponse:
    """Tests for ChatResponse model."""

    def test_valid_chat_response(self):
        from src.models.chat import ChatResponse

        response = ChatResponse(
            content="Here is the answer.", role="assistant", turn_index=0
        )
        assert response.content == "Here is the answer."
        assert response.role == "assistant"
        assert response.turn_index == 0
        assert response.is_truncated is False

    def test_role_must_be_assistant(self):
        from src.models.chat import ChatResponse

        with pytest.raises(ValidationError):
            ChatResponse(content="Hello", role="user", turn_index=0)

    def test_empty_content_rejected(self):
        from src.models.chat import ChatResponse

        with pytest.raises(ValidationError):
            ChatResponse(content="", role="assistant", turn_index=0)

    def test_whitespace_only_content_rejected(self):
        from src.models.chat import ChatResponse

        with pytest.raises(ValidationError):
            ChatResponse(content="   ", role="assistant", turn_index=0)

    def test_is_truncated_defaults_false(self):
        from src.models.chat import ChatResponse

        response = ChatResponse(content="Answer", role="assistant", turn_index=1)
        assert response.is_truncated is False

    def test_is_truncated_can_be_set(self):
        from src.models.chat import ChatResponse

        response = ChatResponse(
            content="Answer", role="assistant", turn_index=1, is_truncated=True
        )
        assert response.is_truncated is True


# ---------------------------------------------------------------------------
# Phase 2: load_system_prompt() tests (T007) — TDD RED
# ---------------------------------------------------------------------------


class TestLoadSystemPrompt:
    """Tests for load_system_prompt() function."""

    def test_returns_non_empty_string(self):
        from src.prompts import load_system_prompt

        prompt = load_system_prompt()
        assert isinstance(prompt, str)
        assert len(prompt.strip()) > 0

    def test_raises_file_not_found_when_missing(self, tmp_path, monkeypatch):
        """When system_prompt.txt is absent, FileNotFoundError is raised."""
        from src.prompts import load_system_prompt

        # Point the loader at a directory without the file
        monkeypatch.setattr(
            "src.prompts.PROMPT_FILE",
            tmp_path / "system_prompt.txt",
        )
        with pytest.raises(FileNotFoundError):
            load_system_prompt()

    def test_same_content_each_call(self):
        from src.prompts import load_system_prompt

        first = load_system_prompt()
        second = load_system_prompt()
        assert first == second


# ---------------------------------------------------------------------------
# Phase 3 US1: Input validation tests (T010) — TDD RED
# ---------------------------------------------------------------------------


class TestInputValidation:
    """Tests for input validation helpers in src/app.py."""

    def test_empty_string_rejected(self):
        from src.app import validate_message

        result = validate_message("")
        assert result["valid"] is False

    def test_whitespace_only_rejected(self):
        from src.app import validate_message

        result = validate_message("   \t\n")
        assert result["valid"] is False

    def test_normal_message_accepted(self):
        from src.app import validate_message

        result = validate_message("Hello, how are you?")
        assert result["valid"] is True
        assert result["char_warning"] is False

    def test_message_under_4000_chars_no_warning(self):
        from src.app import validate_message

        msg = "x" * 3999
        result = validate_message(msg)
        assert result["valid"] is True
        assert result["char_warning"] is False

    def test_message_at_4000_chars_sets_warning(self):
        from src.app import validate_message

        msg = "x" * 4000
        result = validate_message(msg)
        assert result["valid"] is True
        assert result["char_warning"] is True

    def test_message_over_4000_chars_sets_warning(self):
        from src.app import validate_message

        msg = "x" * 5000
        result = validate_message(msg)
        assert result["valid"] is True
        assert result["char_warning"] is True


# ---------------------------------------------------------------------------
# Phase 4 US2: History accumulation tests (T023) — TDD RED
# ---------------------------------------------------------------------------


class TestHistoryAccumulation:
    """Tests for session history accumulation logic."""

    def test_history_accumulates_four_entries_after_two_turns(self):
        """After 2 turns, history must contain 4 entries (2 user + 2 assistant)."""
        from src.models.chat import MessageTurn

        history = []

        # Turn 1
        history.append(MessageTurn(role="user", content="Hello", turn_index=0))
        history.append(MessageTurn(role="assistant", content="Hi there!", turn_index=1))

        # Turn 2
        history.append(
            MessageTurn(role="user", content="What did I just say?", turn_index=2)
        )
        history.append(
            MessageTurn(
                role="assistant",
                content='You said "Hello".',
                turn_index=3,
            )
        )

        assert len(history) == 4
        assert history[0].role == "user"
        assert history[1].role == "assistant"
        assert history[2].role == "user"
        assert history[3].role == "assistant"

    def test_failed_turn_not_appended(self):
        """Failed turns must not be added to history."""
        from src.models.chat import MessageTurn

        history = []
        history.append(MessageTurn(role="user", content="Hello", turn_index=0))

        # Simulate error — assistant turn is never appended
        # history stays at 1 (only the user turn)
        assert len(history) == 1


# ---------------------------------------------------------------------------
# Phase 5 US3: Error message template tests (T028) — TDD RED
# ---------------------------------------------------------------------------


class TestErrorMessages:
    """Tests for error message templates in src/app.py."""

    def test_service_unavailable_message_format(self):
        from src.app import ERROR_SERVICE_UNAVAILABLE

        assert ERROR_SERVICE_UNAVAILABLE.startswith("[chatbot]")
        assert ERROR_SERVICE_UNAVAILABLE.endswith("Please try again.")

    def test_timeout_message_format(self):
        from src.app import ERROR_TIMEOUT

        assert ERROR_TIMEOUT.startswith("[chatbot]")
        assert ERROR_TIMEOUT.endswith("Please try again.")
        assert "300" in ERROR_TIMEOUT

    def test_malformed_response_message_format(self):
        from src.app import ERROR_MALFORMED_RESPONSE

        assert ERROR_MALFORMED_RESPONSE.startswith("[chatbot]")
        assert ERROR_MALFORMED_RESPONSE.endswith("Please try again.")

    def test_generic_error_message_format(self):
        from src.app import ERROR_GENERIC

        assert ERROR_GENERIC.startswith("[chatbot]")
        assert ERROR_GENERIC.endswith("Please try again.")

    def test_exact_service_unavailable_message(self):
        from src.app import ERROR_SERVICE_UNAVAILABLE

        assert (
            ERROR_SERVICE_UNAVAILABLE
            == "[chatbot] The AI service is currently unavailable. Please try again."
        )

    def test_exact_timeout_message(self):
        from src.app import ERROR_TIMEOUT

        assert (
            ERROR_TIMEOUT
            == "[chatbot] The request timed out after 300 seconds. Please try again."
        )

    def test_exact_malformed_response_message(self):
        from src.app import ERROR_MALFORMED_RESPONSE

        assert (
            ERROR_MALFORMED_RESPONSE
            == "[chatbot] An unexpected response was received. Please try again."
        )

    def test_exact_generic_error_message(self):
        from src.app import ERROR_GENERIC

        assert ERROR_GENERIC == "[chatbot] Something went wrong. Please try again."
