"""
LangGraph state definition for the Talent Market Scout agent.
"""
from typing import Any, Optional
from typing_extensions import TypedDict, Annotated
from langgraph.graph.message import add_messages


import operator
from typing import Annotated, Literal, TypedDict


class ScoutState(TypedDict, total=False):
    # --- input ---
    raw_request: str
    resume_text: str | None          # optional upload, extracted in the router

    # --- guardrail / routing ---
    intent: Literal["search", "general", "both_required"]
    intent_reason: str               # short reason, for the run notes

    # --- intermediate & final output ---
    response: str                    # single field all nodes write their draft reply to
    history: Annotated[list[str], operator.add]  # past final responses, appended per turn

    # --- understanding the request ---
    resume_profile: dict | None      # structured profile from resume_analysis
    role: str | None
    location: str | None
    needs_clarification: bool
    questions: list[str]             # asked at the pause
    answers: list[str]               # user's replies, aligned with questions

    # --- searching ---
    search_plan: dict                # titles, what_or / title_only / what_exclude, where, country, target
    postings: list[dict]             # deduped across fetch retries
    retry_count: int                 # broaden at most 2 times

    # --- output ---
    analysis: dict                   # numbers computed in Python (demand, salary, skills, resume fit)
    brief: dict
    brief_md: str
    run_notes: Annotated[list[str], operator.add]   # reducer: nodes append