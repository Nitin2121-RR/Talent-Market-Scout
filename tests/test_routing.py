"""
Tests for intent routing and graph node logic.

Covers: classify_intent routing decisions, check_clarity, and
the broaden / plan_search path.
"""
import pytest
from unittest.mock import MagicMock, patch
from langchain_core.messages import HumanMessage, AIMessage

from app.nodes import decline, no_data
from app.graph import route_after_intent, route_after_clarity, route_after_fetch


# ---------------------------------------------------------------------------
# route_after_intent
# ---------------------------------------------------------------------------

class TestRouteAfterIntent:
    def _state(self, intent):
        return {"intent": intent, "messages": [], "awaiting_input": False}

    def test_search_jobs_routes_to_check_clarity(self):
        assert route_after_intent(self._state("search_jobs")) == "check_clarity"

    def test_general_question_routes_to_answer_general(self):
        assert route_after_intent(self._state("general_question")) == "answer_general"

    def test_out_of_scope_routes_to_decline(self):
        assert route_after_intent(self._state("out_of_scope")) == "decline"

    def test_unknown_intent_falls_back_to_decline(self):
        assert route_after_intent(self._state("gibberish")) == "decline"


# ---------------------------------------------------------------------------
# route_after_clarity
# ---------------------------------------------------------------------------

class TestRouteAfterClarity:
    def test_awaiting_input_routes_to_clarify(self):
        state = {"awaiting_input": True, "messages": []}
        assert route_after_clarity(state) == "clarify"

    def test_not_awaiting_routes_to_plan_search(self):
        state = {"awaiting_input": False, "messages": []}
        assert route_after_clarity(state) == "plan_search"


# ---------------------------------------------------------------------------
# route_after_fetch
# ---------------------------------------------------------------------------

class TestRouteAfterFetch:
    def test_empty_postings_routes_to_no_data(self):
        assert route_after_fetch({"postings": []}) == "no_data"

    def test_none_postings_routes_to_no_data(self):
        assert route_after_fetch({"postings": None}) == "no_data"

    def test_postings_present_routes_to_analyse(self):
        assert route_after_fetch({"postings": [{"id": "1"}]}) == "analyse"


# ---------------------------------------------------------------------------
# decline node
# ---------------------------------------------------------------------------

class TestDeclineNode:
    def test_returns_out_of_scope_message(self):
        result = decline({"messages": [], "awaiting_input": False})
        assert result["answer"]
        assert len(result["messages"]) == 1
        assert isinstance(result["messages"][0], AIMessage)


# ---------------------------------------------------------------------------
# no_data node
# ---------------------------------------------------------------------------

class TestNoDataNode:
    def test_returns_helpful_message(self):
        state = {
            "messages": [],
            "awaiting_input": False,
            "postings": [],
            "search_params": {"what": "data scientist", "where": "Mars"},
        }
        result = no_data(state)
        assert "data scientist" in result["answer"]
        assert "Mars" in result["answer"]
