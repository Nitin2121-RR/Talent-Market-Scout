"""
LangGraph graph for Talent Market Scout.

Flow:
    intake
      ├─ (Send) → classify_intent  ─┐
      └─ (Send) → resume_analysis  ─┤  (parallel)
                                     ▼
                               join_intake
                                   ├─ general        → answer_general ──────────────────┐
                                   ├─ search         → check_clarity                    │
                                   └─ both_required  → check_clarity                    │
                                          ├─ needs clarification → clarify ⏸ → plan_search
                                          └─ clear               → plan_search
                                       → fetch_postings
                                           ├─ thin  → broaden (max 2×)
                                           ├─ good  → analyse → write_brief
                                           │                     ├─ search        ───────┤
                                           │                     └─ both_required → answer_general
                                           └─ zero  → no_data_brief
                                                           ├─ search        ────────────┤
                                                           └─ both_required → answer_general
                                                                                        │
                                                                              save_history → END
"""
from langgraph.graph import StateGraph, END
from langgraph.checkpoint.memory import MemorySaver
from langgraph.types import Send

from app.state import ScoutState
from app.nodes import (
    intake,
    classify_intent,
    resume_analysis,
    join_intake,
    answer_general,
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
# Fan-out: intake → [classify_intent, resume_analysis] in parallel
# ---------------------------------------------------------------------------

def _fan_out(state: ScoutState) -> list[Send]:
    """Dispatch classify_intent and resume_analysis simultaneously."""
    return [
        Send("classify_intent", state),
        Send("resume_analysis", state),
    ]


# ---------------------------------------------------------------------------
# Routing functions
# ---------------------------------------------------------------------------

def _route_intent(state: ScoutState) -> str:
    return "answer_general" if state.get("intent") == "general" else "check_clarity"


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
    return "answer_general" if state.get("intent") == "both_required" else "save_history"


# ---------------------------------------------------------------------------
# Graph builder
# ---------------------------------------------------------------------------

def build_graph(checkpointer: MemorySaver):
    builder = StateGraph(ScoutState)

    builder.add_node("intake",          intake)
    builder.add_node("classify_intent", classify_intent)
    builder.add_node("resume_analysis", resume_analysis)
    builder.add_node("join_intake",     join_intake)
    builder.add_node("answer_general",  answer_general)
    builder.add_node("check_clarity",   check_clarity)
    builder.add_node("clarify",         clarify)
    builder.add_node("plan_search",     plan_search)
    builder.add_node("fetch_postings",  fetch_postings)
    builder.add_node("broaden",         broaden)
    builder.add_node("analyse",         analyse)
    builder.add_node("write_brief",     write_brief)
    builder.add_node("no_data_brief",   no_data_brief)
    builder.add_node("save_history",    save_history)

    # intake fans out to both parallel nodes
    builder.set_entry_point("intake")
    builder.add_conditional_edges("intake", _fan_out, ["classify_intent", "resume_analysis"])

    # both parallel nodes converge on join_intake
    builder.add_edge("classify_intent", "join_intake")
    builder.add_edge("resume_analysis", "join_intake")

    # join_intake routes by intent
    builder.add_conditional_edges(
        "join_intake", _route_intent,
        {"answer_general": "answer_general", "check_clarity": "check_clarity"},
    )

    builder.add_edge("answer_general", "save_history")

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

    builder.add_conditional_edges(
        "write_brief", _route_after_brief,
        {"answer_general": "answer_general", "save_history": "save_history"},
    )

    builder.add_conditional_edges(
        "no_data_brief", _route_after_brief,
        {"answer_general": "answer_general", "save_history": "save_history"},
    )

    builder.add_edge("save_history", END)

    return builder.compile(checkpointer=checkpointer)
