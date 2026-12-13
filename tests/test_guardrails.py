"""
Tests for app/guardrails.py

Covers: out-of-scope detection for mixed messages, off-topic messages,
and in-scope job/career messages.
"""
import pytest
from unittest.mock import MagicMock


# ---------------------------------------------------------------------------
# is_in_scope (mocked LLM)
# ---------------------------------------------------------------------------

from app.guardrails import is_in_scope, OUT_OF_SCOPE_DECLINE_MESSAGE


def _mock_llm(reply: str):
    llm = MagicMock()
    llm.invoke.return_value = MagicMock(content=reply)
    return llm


class TestIsInScope:
    def test_job_search_query_is_in_scope(self):
        llm = _mock_llm("YES")
        assert is_in_scope("Find me a software engineer job in London", llm) is True

    def test_salary_question_is_in_scope(self):
        llm = _mock_llm("YES")
        assert is_in_scope("What is the average salary for a data scientist?", llm) is True

    def test_weather_query_is_out_of_scope(self):
        llm = _mock_llm("NO")
        assert is_in_scope("What is the weather in Paris today?", llm) is False

    def test_cooking_question_is_out_of_scope(self):
        llm = _mock_llm("NO")
        assert is_in_scope("How do I make pasta carbonara?", llm) is False

    def test_mixed_message_treated_by_llm_response(self):
        # LLM decides; we just trust the response
        llm_yes = _mock_llm("YES")
        llm_no = _mock_llm("NO")
        msg = "Tell me a joke and also find me jobs in Austin"
        assert is_in_scope(msg, llm_yes) is True
        assert is_in_scope(msg, llm_no) is False

    def test_llm_called_with_message(self):
        llm = _mock_llm("YES")
        is_in_scope("find python jobs", llm)
        llm.invoke.assert_called_once()
        call_arg = llm.invoke.call_args[0][0]
        assert "find python jobs" in call_arg


# ---------------------------------------------------------------------------
# Decline message content
# ---------------------------------------------------------------------------

class TestDeclineMessage:
    def test_decline_message_is_non_empty(self):
        assert len(OUT_OF_SCOPE_DECLINE_MESSAGE) > 0

    def test_decline_message_mentions_jobs(self):
        assert "job" in OUT_OF_SCOPE_DECLINE_MESSAGE.lower()
