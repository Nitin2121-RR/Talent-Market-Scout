"""
Node implementations for Talent Market Scout.

Schemas  → app/schemas_llm.py
Prompts  → app/prompts.py
"""

import os
from collections import Counter
from typing import Any

from langchain_openai import ChatOpenAI
from langchain_google_genai import ChatGoogleGenerativeAI
from langgraph.types import interrupt

from app.state import ScoutState
from app.schemas_llm import IntentOutput, ResumeProfile, ClarityCheck, SearchPlan
from app.prompts import (
    classify_intent_prompt,
    answer_general_messages,
    answer_general_both_messages,
    resume_analysis_prompt,
    check_clarity_prompt,
    plan_search_prompt,
    resume_fit_prompt,
    write_brief_prompt,
    save_history_prompt,
)
from app.tools import search_adzuna, search_jooble
from app.stats import dedupe, salary_stats, confidence_score


# ---------------------------------------------------------------------------
# LLM singletons
# Primary : OpenAI gpt-4o-mini  |  Fallback : Gemini 3.5 Flash-Lite
# ---------------------------------------------------------------------------

def _make_llms():
    primary = ChatGoogleGenerativeAI(
        model=os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite"),
        google_api_key=os.getenv("GEMINI_API_KEY", ""),
        temperature=0,
    )
    fallback = ChatOpenAI(
        model=os.getenv("OPENAI_MODEL", "gpt-4o-mini"),
        temperature=0,
    )
    return primary, fallback


_plain_llm_instance   = None
_intent_llm_instance  = None
_resume_llm_instance  = None
_clarity_llm_instance = None
_plan_llm_instance    = None


def _plain_llm():
    global _plain_llm_instance
    if _plain_llm_instance is None:
        p, f = _make_llms()
        _plain_llm_instance = p.with_fallbacks([f])
    return _plain_llm_instance


def _intent_llm():
    global _intent_llm_instance
    if _intent_llm_instance is None:
        p, f = _make_llms()
        _intent_llm_instance = p.with_structured_output(IntentOutput).with_fallbacks(
            [f.with_structured_output(IntentOutput)]
        )
    return _intent_llm_instance


def _resume_llm():
    global _resume_llm_instance
    if _resume_llm_instance is None:
        p, f = _make_llms()
        _resume_llm_instance = p.with_structured_output(ResumeProfile).with_fallbacks(
            [f.with_structured_output(ResumeProfile)]
        )
    return _resume_llm_instance


def _clarity_llm():
    global _clarity_llm_instance
    if _clarity_llm_instance is None:
        p, f = _make_llms()
        _clarity_llm_instance = p.with_structured_output(ClarityCheck).with_fallbacks(
            [f.with_structured_output(ClarityCheck)]
        )
    return _clarity_llm_instance


def _plan_llm():
    global _plan_llm_instance
    if _plan_llm_instance is None:
        p, f = _make_llms()
        _plan_llm_instance = p.with_structured_output(SearchPlan).with_fallbacks(
            [f.with_structured_output(SearchPlan)]
        )
    return _plan_llm_instance


def _text(content) -> str:
    """Coerce LangChain response content (str or list of blocks) to plain str."""
    if isinstance(content, list):
        return " ".join(
            block.get("text", "") if isinstance(block, dict) else str(block)
            for block in content
        )
    return str(content)


# ---------------------------------------------------------------------------
# intake
# ---------------------------------------------------------------------------

def intake(state: ScoutState) -> dict[str, Any]:
    return {
        "postings":    state.get("postings") or [],
        "retry_count": state.get("retry_count") or 0,
        "run_notes":   ["intake: request received"],
    }


# ---------------------------------------------------------------------------
# classify_intent
# ---------------------------------------------------------------------------

def classify_intent(state: ScoutState) -> dict[str, Any]:
    result: IntentOutput = _intent_llm().invoke(
        classify_intent_prompt(
            state.get("raw_request", ""),
            history=state.get("history") or [],
        )
    )
    intent = result.intent if result.intent in ("search", "general", "both_required") else "search"
    return {
        "intent":        intent,
        "intent_reason": result.reason,
        "run_notes":     [f"classify_intent: {intent} — {result.reason}"],
    }


# ---------------------------------------------------------------------------
# answer_general
# Used by both "general" and "both_required" intents.
# "general"       → plain career/job-market advice, no live data.
# "both_required" → runs AFTER write_brief/no_data_brief, so analysis and
#                   brief_md are already in state; uses the enriched prompt.
# ---------------------------------------------------------------------------

def answer_general(state: ScoutState) -> dict[str, Any]:
    intent  = state.get("intent", "general")
    history = state.get("history") or []

    if intent == "both_required":
        analysis = state.get("analysis") or {}
        salary   = analysis.get("salary", {})
        messages = answer_general_both_messages(
            raw=state.get("raw_request", ""),
            role=analysis.get("role", ""),
            location=analysis.get("location", ""),
            posting_count=analysis.get("posting_count", 0),
            confidence=analysis.get("confidence", 0),
            salary=salary,
            top_skills=analysis.get("top_skills", []),
            resume_fit=analysis.get("resume_fit"),
            brief_md=state.get("brief_md", ""),
            history=history,
        )
        note = "answer_general: responded with live market data (both_required)"
    else:
        messages = answer_general_messages(state.get("raw_request", ""), history=history)
        note     = "answer_general: responded"

    resp = _plain_llm().invoke(messages)
    return {
        "response": _text(resp.content),
        "run_notes": [note],
    }


# ---------------------------------------------------------------------------
# resume_analysis
# ---------------------------------------------------------------------------

def resume_analysis(state: ScoutState) -> dict[str, Any]:
    text = state.get("resume_text") or ""
    if not text.strip():
        return {"resume_profile": None, "run_notes": ["resume_analysis: skipped"]}

    result: ResumeProfile = _resume_llm().invoke(resume_analysis_prompt(text))
    return {
        "resume_profile": result.model_dump(),
        "run_notes":      ["resume_analysis: profile extracted"],
    }


# ---------------------------------------------------------------------------
# check_clarity
# ---------------------------------------------------------------------------

def check_clarity(state: ScoutState) -> dict[str, Any]:
    answers = state.get("answers") or []
    if answers:
        return {
            "needs_clarification": False,
            "questions":           [],
            "run_notes":           ["check_clarity: answers present, skipping"],
        }

    profile = state.get("resume_profile") or {}
    result: ClarityCheck = _clarity_llm().invoke(
        check_clarity_prompt(
            raw=state.get("raw_request", ""),
            current_title=profile.get("current_title", ""),
            locations=profile.get("locations", []),
            history=state.get("history") or [],
        )
    )

    questions = result.questions[:3]
    needs     = not result.has_role or not result.has_location

    if needs and questions:
        return {
            "needs_clarification": True,
            "questions":           questions,
            "run_notes": [
                f"check_clarity: has_role={result.has_role}, "
                f"has_location={result.has_location} → {len(questions)} question(s)"
            ],
        }

    return {
        "needs_clarification": False,
        "questions":           [],
        "run_notes": [
            f"check_clarity: has_role={result.has_role}, "
            f"has_location={result.has_location} → clear"
        ],
    }


# ---------------------------------------------------------------------------
# clarify  — interrupt() pauses here until user answers
# ---------------------------------------------------------------------------

def clarify(state: ScoutState) -> dict[str, Any]:
    user_answer: str = interrupt(state.get("questions") or [])
    existing = list(state.get("answers") or [])
    existing.append(user_answer)
    return {
        "answers":             existing,
        "needs_clarification": False,
        "run_notes":           ["clarify: user answered, resuming"],
    }


# ---------------------------------------------------------------------------
# plan_search
# ---------------------------------------------------------------------------

def plan_search(state: ScoutState) -> dict[str, Any]:
    raw     = state.get("raw_request", "")
    result: SearchPlan = _plan_llm().invoke(
        plan_search_prompt(
            raw=raw,
            answers=state.get("answers") or [],
            profile=state.get("resume_profile"),
            history=state.get("history") or [],
        )
    )

    plan = result.model_dump()
    if not plan.get("what"):
        plan["what"] = raw

    if str(plan.get("where", "")).lower() in ("remote", "worldwide", "anywhere", "global"):
        plan["where"]  = ""
        plan["remote"] = True

    return {
        "search_plan": plan,
        "run_notes":   [
            f"plan_search: '{plan['what']}' in {plan['country']} where='{plan['where']}'"
        ],
    }


# ---------------------------------------------------------------------------
# fetch_postings
# ---------------------------------------------------------------------------

def fetch_postings(state: ScoutState) -> dict[str, Any]:
    plan = state.get("search_plan") or {}

    adzuna_results = search_adzuna(
        what=plan.get("what", ""),
        where=plan.get("where", ""),
        country=plan.get("country", "us"),
        what_or=plan.get("what_or"),
        title_only=plan.get("title_only", False),
        what_exclude=plan.get("what_exclude"),
        results_per_page=plan.get("results_per_page", 20),
    )
    jooble_results = search_jooble(
        keywords=plan.get("what", ""),
        location=plan.get("where", "") or plan.get("country", ""),
    )

    unique = dedupe((state.get("postings") or []) + adzuna_results + jooble_results)
    return {
        "postings":  unique,
        "run_notes": [
            f"fetch_postings: adzuna={len(adzuna_results)}, "
            f"jooble={len(jooble_results)}, total={len(unique)} after dedup"
        ],
    }


# ---------------------------------------------------------------------------
# broaden
# ---------------------------------------------------------------------------

def broaden(state: ScoutState) -> dict[str, Any]:
    plan  = dict(state.get("search_plan") or {})
    retry = (state.get("retry_count") or 0) + 1

    if retry == 1:
        plan["title_only"]       = False
        plan["what_exclude"]     = None
        plan["results_per_page"] = 40
    else:
        plan["what_or"]          = None
        plan["title_only"]       = False
        plan["what_exclude"]     = None
        plan["results_per_page"] = 50

    adzuna_results = search_adzuna(
        what=plan.get("what", ""),
        where=plan.get("where", ""),
        country=plan.get("country", "us"),
        what_or=plan.get("what_or"),
        title_only=plan.get("title_only", False),
        what_exclude=plan.get("what_exclude"),
        results_per_page=plan.get("results_per_page", 40),
    )
    jooble_results = search_jooble(
        keywords=plan.get("what", ""),
        location=plan.get("where", "") or plan.get("country", ""),
    )

    unique = dedupe((state.get("postings") or []) + adzuna_results + jooble_results)
    return {
        "search_plan": plan,
        "postings":    unique,
        "retry_count": retry,
        "run_notes":   [
            f"broaden (retry {retry}): adzuna={len(adzuna_results)}, "
            f"jooble={len(jooble_results)}, total={len(unique)}"
        ],
    }


# ---------------------------------------------------------------------------
# analyse
# ---------------------------------------------------------------------------

def analyse(state: ScoutState) -> dict[str, Any]:
    postings    = state.get("postings") or []
    resume_text = state.get("resume_text") or ""
    plan        = state.get("search_plan") or {}

    stats      = salary_stats(postings)
    confidence = confidence_score(postings)

    fit: float | None = None
    if resume_text.strip() and postings:
        snippets = "\n".join(
            p.get("description", "")[:300]
            for p in postings[:5] if p.get("description")
        )
        if snippets:
            try:
                resp = _plain_llm().invoke(resume_fit_prompt(resume_text, snippets))
                fit  = float(_text(resp.content).strip())
            except Exception:
                fit = None

    SKILL_TOKENS = [
        "python", "sql", "java", "javascript", "typescript", "react", "node",
        "aws", "gcp", "azure", "docker", "kubernetes", "spark", "kafka", "dbt",
        "tableau", "power bi", "excel", "pandas", "machine learning",
        "deep learning", "nlp", "data engineering", "analytics", "product",
    ]
    counter: Counter = Counter()
    for p in postings:
        desc = (p.get("description") or "").lower()
        for skill in SKILL_TOKENS:
            if skill in desc:
                counter[skill] += 1

    return {
        "analysis": {
            "posting_count": len(postings),
            "confidence":    confidence,
            "salary":        stats,
            "top_skills":    [s for s, _ in counter.most_common(10)],
            "resume_fit":    fit,
            "country":       plan.get("country", "us"),
            "role":          plan.get("what", ""),
            "location":      plan.get("where", ""),
        },
        "run_notes": [
            f"analyse: {len(postings)} postings, confidence={confidence:.0%}, "
            f"median={stats.get('median')}, fit={fit}"
        ],
    }


# ---------------------------------------------------------------------------
# write_brief
# ---------------------------------------------------------------------------

def write_brief(state: ScoutState) -> dict[str, Any]:
    analysis = state.get("analysis") or {}
    postings = state.get("postings") or []
    salary   = analysis.get("salary", {})

    top_postings_text = "\n".join(
        f"- {p.get('title','?')} @ {p.get('company',{}).get('display_name','?')} "
        f"({p.get('location',{}).get('display_name','?')}) "
        f"— {p.get('salary_min','?')}–{p.get('salary_max','?')}"
        for p in postings[:10]
    )

    prompt  = write_brief_prompt(
        role=analysis.get("role", ""),
        location=analysis.get("location", ""),
        country=analysis.get("country", "us"),
        posting_count=analysis.get("posting_count", 0),
        confidence=analysis.get("confidence", 0),
        salary=salary,
        top_skills=analysis.get("top_skills", []),
        top_postings_text=top_postings_text,
        resume_fit=analysis.get("resume_fit"),
    )
    content = _text(_plain_llm().invoke(prompt).content)

    return {
        "brief": {
            "role":          analysis.get("role"),
            "location":      analysis.get("location"),
            "posting_count": analysis.get("posting_count"),
            "confidence":    analysis.get("confidence"),
            "salary":        salary,
            "top_skills":    analysis.get("top_skills"),
            "resume_fit":    analysis.get("resume_fit"),
        },
        "brief_md":  content,
        "response":  content,
        "run_notes": ["write_brief: brief composed"],
    }


# ---------------------------------------------------------------------------
# no_data_brief
# ---------------------------------------------------------------------------

def no_data_brief(state: ScoutState) -> dict[str, Any]:
    plan  = state.get("search_plan") or {}
    retry = state.get("retry_count", 0)

    text = (
        f"I searched for **{plan.get('what', 'that role')}** "
        f"in **{plan.get('where') or plan.get('country', 'that location')}** "
        f"across {retry + 1} attempt(s) but found no results.\n\n"
        "**Suggestions:**\n"
        "- Try a broader or alternate job title\n"
        "- Expand the location (e.g. country-wide instead of a specific city)\n"
        "- Remove niche keywords from the query\n"
        "- Best Adzuna coverage: US, GB, AU, CA, IN"
    )
    return {
        "response":  text,
        "brief_md":  text,
        "run_notes": [f"no_data_brief: zero results after {retry} broaden attempt(s)"],
    }


# ---------------------------------------------------------------------------
# save_history
# Receives the draft `response` from whichever path ran (general / search /
# both_required) plus the full conversation history accumulated so far.
# The LLM synthesises a single, coherent final reply that is consistent with
# what was said in earlier turns, then appends it to `history`.
# ---------------------------------------------------------------------------

def save_history(state: ScoutState) -> dict[str, Any]:
    draft   = state.get("response") or ""
    history = state.get("history") or []

    messages = save_history_prompt(draft=draft, history=history)
    final    = _text(_plain_llm().invoke(messages).content)

    return {
        "response":  final,
        "history":   [final],          # operator.add appends this turn to history
        "run_notes": ["save_history: final response synthesised"],
    }
