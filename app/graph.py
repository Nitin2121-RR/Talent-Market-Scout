"""
LangGraph graph for Talent Market Scout.

Flow:
    intake → classify_intent
                ├─ general        → answer_general ──────────────────────┐
                ├─ search         → resume_analysis ──┐                  │
                └─ both_required  → resume_analysis ──┤                  │
                                                       ▼                  │
                                          check_clarity                   │
                                              ├─ needs clarification → clarify ⏸ → plan_search
                                              └─ clear               → plan_search
                                          → fetch_postings                │
                                              ├─ thin  → broaden (max 2×) │
                                              ├─ good  → analyse → write_brief
                                              │                     ├─ search        ─┐│
                                              │                     └─ both_required → answer_general
                                              └─ zero  → no_data_brief              ││
                                                              ├─ search        ──────┘│
                                                              └─ both_required → answer_general
                                                                                      │
                                                                              save_history → END
"""
from langgraph.graph import StateGraph, END
from langgraph.checkpoint.memory import MemorySaver
from langgraph.types import Command

from app.state import ScoutState
from app.nodes import (
    intake,
    classify_intent,
    answer_general,
    resume_analysis,
    check_clarity,
    clarify,
    plan_search,
    fetch_postings,
    broaden,
    analyse,
    write_brief,
    no_data_brief,
    save_history,
)


# ---------------------------------------------------------------------------
# Routing functions
# ---------------------------------------------------------------------------

def _route_intent(state: ScoutState) -> str:
    return "answer_general" if state.get("intent") == "general" else "resume_analysis"


def _route_clarity(state: ScoutState) -> str:
    return "clarify" if state.get("needs_clarification") else "plan_search"


def _route_after_fetch(state: ScoutState) -> str:
    postings = state.get("postings") or []
    if not postings:
        return "no_data_brief"
    if len(postings) < 5 and (state.get("retry_count") or 0) < 2:
        return "broaden"
    return "analyse"


def _route_after_broaden(state: ScoutState) -> str:
    postings = state.get("postings") or []
    if not postings:
        return "no_data_brief"
    if len(postings) < 5 and (state.get("retry_count") or 0) < 2:
        return "broaden"
    return "analyse"


def _route_after_brief(state: ScoutState) -> str:
    """After write_brief or no_data_brief — both_required goes to answer_general."""
    return "answer_general" if state.get("intent") == "both_required" else "save_history"


# ---------------------------------------------------------------------------
# Graph builder
# ---------------------------------------------------------------------------

def build_graph(checkpointer: MemorySaver):
    builder = StateGraph(ScoutState)

    builder.add_node("intake",          intake)
    builder.add_node("classify_intent", classify_intent)
    builder.add_node("answer_general",  answer_general)
    builder.add_node("resume_analysis", resume_analysis)
    builder.add_node("check_clarity",   check_clarity)
    builder.add_node("clarify",         clarify)
    builder.add_node("plan_search",     plan_search)
    builder.add_node("fetch_postings",  fetch_postings)
    builder.add_node("broaden",         broaden)
    builder.add_node("analyse",         analyse)
    builder.add_node("write_brief",     write_brief)
    builder.add_node("no_data_brief",   no_data_brief)
    builder.add_node("save_history",    save_history)

    builder.set_entry_point("intake")
    builder.add_edge("intake", "classify_intent")

    builder.add_conditional_edges(
        "classify_intent", _route_intent,
        {"answer_general": "answer_general", "resume_analysis": "resume_analysis"},
    )

    builder.add_edge("answer_general",  "save_history")
    builder.add_edge("resume_analysis", "check_clarity")

    builder.add_conditional_edges(
        "check_clarity", _route_clarity,
        {"clarify": "clarify", "plan_search": "plan_search"},
    )

    builder.add_edge("clarify",     "plan_search")
    builder.add_edge("plan_search", "fetch_postings")

    builder.add_conditional_edges(
        "fetch_postings", _route_after_fetch,
        {"broaden": "broaden", "analyse": "analyse", "no_data_brief": "no_data_brief"},
    )

    builder.add_conditional_edges(
        "broaden", _route_after_broaden,
        {"broaden": "broaden", "analyse": "analyse", "no_data_brief": "no_data_brief"},
    )

    builder.add_edge("analyse", "write_brief")

    # write_brief → save_history (search) or answer_general (both_required)
    builder.add_conditional_edges(
        "write_brief", _route_after_brief,
        {"answer_general": "answer_general", "save_history": "save_history"},
    )

    # no_data_brief → save_history (search) or answer_general (both_required)
    builder.add_conditional_edges(
        "no_data_brief", _route_after_brief,
        {"answer_general": "answer_general", "save_history": "save_history"},
    )

    # save_history is the single exit point for every path
    builder.add_edge("save_history", END)

    return builder.compile(checkpointer=checkpointer)
