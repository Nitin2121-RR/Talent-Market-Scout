"""
Prompt builder functions for Talent Market Scout nodes.
"""
from app.guardrails import ANSWER_GENERAL_SYSTEM_PROMPT


def classify_intent_prompt(raw: str, history: list[str] | None = None) -> str:
    history_block = ""
    if history:
        history_block = (
            "\nConversation so far:\n"
            + "\n".join(f"Turn {i+1}: {h}" for i, h in enumerate(history))
            + "\n"
        )
    return (
        "Classify the NEW message into one intent:\n"
        "  'search'        — user wants live job postings / market data.\n"
        "  'general'       — career advice, salary questions, resume tips (no live search).\n"
        "  'both_required' — advice + live market data together.\n"
        "Use prior turns to resolve ambiguous follow-ups "
        "(e.g. 'what about London?' after a prior search → 'search').\n"
        "Doubt between search/both_required → both_required. "
        "Doubt between general/search → search.\n"
        f"{history_block}"
        f"\nNew message: {raw}"
    )


def answer_general_messages(
    raw: str,
    history: list[str] | None = None,
    resume_profile: dict | None = None,
) -> list[dict]:
    resume_block = ""
    if resume_profile and resume_profile.get("current_title"):
        resume_block = (
            f"\n\nCandidate profile from uploaded resume:\n"
            f"- Title: {resume_profile.get('current_title')}\n"
            f"- Experience: ~{resume_profile.get('years_exp', 0)} years\n"
            f"- Skills: {', '.join(resume_profile.get('top_skills', [])[:8])}\n"
            f"- Industries: {', '.join(resume_profile.get('industries', []))}\n"
            f"- Locations: {', '.join(resume_profile.get('locations', []))}\n"
            f"- Summary: {resume_profile.get('summary', '')}"
        )
    system = ANSWER_GENERAL_SYSTEM_PROMPT + resume_block
    msgs: list[dict] = [{"role": "system", "content": system}]
    for past in (history or []):
        msgs.append({"role": "assistant", "content": past})
    msgs.append({"role": "user", "content": raw})
    return msgs


def answer_general_both_messages(
    raw: str,
    role: str,
    location: str,
    posting_count: int,
    confidence: float,
    salary: dict,
    top_skills: list[str],
    resume_fit: float | None,
    brief_md: str,
    history: list[str] | None = None,
    resume_profile: dict | None = None,
) -> list[dict]:
    fit_line = f", fit: {resume_fit:.0%}" if resume_fit else ""
    resume_block = ""
    if resume_profile and resume_profile.get("current_title"):
        resume_block = (
            f"\nCandidate profile:\n"
            f"- Title: {resume_profile.get('current_title')}\n"
            f"- Experience: ~{resume_profile.get('years_exp', 0)} years\n"
            f"- Skills: {', '.join(resume_profile.get('top_skills', [])[:8])}\n"
            f"- Summary: {resume_profile.get('summary', '')}\n"
        )
    system = (
        "You are Talent Market Scout. Answer using the live market data below.\n\n"
        f"Role: {role} | Location: {location} | Postings: {posting_count} ({confidence:.0%} confidence)\n"
        f"Salary — min: {salary.get('min')}, median: {salary.get('median')}, max: {salary.get('max')}{fit_line}\n"
        f"Top skills: {', '.join(top_skills)}\n"
        f"{resume_block}"
        f"\nBrief:\n{brief_md}"
    )
    msgs: list[dict] = [{"role": "system", "content": system}]
    for past in (history or []):
        msgs.append({"role": "assistant", "content": past})
    msgs.append({"role": "user", "content": raw})
    return msgs


def resume_analysis_prompt(resume_text: str) -> str:
    return f"Extract a structured professional profile from this resume:\n\n{resume_text[:3000]}"


def check_clarity_prompt(
    raw: str,
    current_title: str,
    locations: list,
    history: list[str] | None = None,
) -> str:
    ctx = f" (Resume: title='{current_title}', locations={locations})" if current_title else ""
    history_block = ""
    if history:
        history_block = (
            "\nPrior conversation:\n"
            + "\n".join(f"Turn {i+1}: {h}" for i, h in enumerate(history))
            + "\n"
            "If role and location were established in a prior turn, treat them as known.\n"
        )
    return (
        f"Job search message: \"{raw}\"{ctx}\n"
        f"{history_block}"
        "Does the combined context specify a job role? A location/remote preference? "
        "If either is still missing, write 1–3 short clarifying questions."
    )


def plan_search_prompt(
    raw: str,
    answers: list[str],
    profile: dict | None,
    history: list[str] | None = None,
) -> str:
    parts = [f"Request: {raw}"]
    if answers:
        parts.append(f"Answers: {' | '.join(answers)}")
    if profile:
        parts.append(
            f"Resume: title={profile.get('current_title')}, "
            f"skills={profile.get('top_skills', [])[:5]}, "
            f"locations={profile.get('locations', [])}"
        )
    if history:
        parts.append(
            "Prior conversation (use to resolve role/location if not explicit above):\n"
            + "\n".join(f"Turn {i+1}: {h}" for i, h in enumerate(history))
        )
    parts.append(
        "Build a job search plan. Silently fix typos in titles/locations. "
        "Use standard job titles and place names."
    )
    return "\n".join(parts)


def resume_fit_prompt(resume_text: str, snippets: str) -> str:
    return (
        "Rate resume-to-market fit 0.0–1.0. Reply with one decimal only.\n\n"
        f"Resume:\n{resume_text[:1500]}\n\nJob requirements:\n{snippets}"
    )


def write_brief_prompt(
    role: str,
    location: str,
    country: str,
    posting_count: int,
    confidence: float,
    salary: dict,
    top_skills: list[str],
    top_postings_text: str,
    resume_fit: float | None,
) -> str:
    fit_line = f"\nFit: {resume_fit:.0%}" if resume_fit else ""
    return (
        "Write a concise Markdown job market brief.\n"
        "Sections: ## Summary, ## Salary Range, ## Top Postings, ## In-Demand Skills, ## Recommendations\n\n"
        f"Role: {role} | Location: {location} | Country: {country}\n"
        f"Postings: {posting_count} | Confidence: {confidence:.0%}\n"
        f"Salary — min: {salary.get('min')}, median: {salary.get('median')}, "
        f"max: {salary.get('max')} (n={salary.get('count')}){fit_line}\n"
        f"Top skills: {', '.join(top_skills)}\n\n"
        f"Top postings:\n{top_postings_text}"
    )


def save_history_prompt(draft: str, history: list[str]) -> list[dict]:
    system = (
        "You are Talent Market Scout. Polish the draft into a final reply. "
        "Stay consistent with prior turns — don't repeat what was already said. "
        "Never add facts not in the draft."
    )
    history_block = ""
    if history:
        history_block = "\n\nPrior turns:\n" + "\n---\n".join(
            f"Turn {i + 1}: {h}" for i, h in enumerate(history)
        )
    return [
        {"role": "system", "content": system},
        {"role": "user",   "content": f"Draft:\n{draft}{history_block}"},
    ]
