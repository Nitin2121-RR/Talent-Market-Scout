"""
Prompt builder functions for Talent Market Scout nodes.
"""
from app.guardrails import ANSWER_GENERAL_SYSTEM_PROMPT


def classify_intent_prompt(raw: str) -> str:
    return (
        "Classify into one intent:\n"
        "  'search'        — user wants live job postings / market data.\n"
        "  'general'       — career advice, salary questions, resume tips (no live search).\n"
        "  'both_required' — advice + live market data together.\n"
        "Doubt between search/both_required → both_required. "
        "Doubt between general/search → search.\n\n"
        f"Message: {raw}"
    )


def answer_general_messages(raw: str, history: list[str] | None = None) -> list[dict]:
    msgs: list[dict] = [{"role": "system", "content": ANSWER_GENERAL_SYSTEM_PROMPT}]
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
) -> list[dict]:
    fit_line = f", fit: {resume_fit:.0%}" if resume_fit else ""
    system = (
        "You are Talent Market Scout. Answer using the live market data below.\n\n"
        f"Role: {role} | Location: {location} | Postings: {posting_count} ({confidence:.0%} confidence)\n"
        f"Salary — min: {salary.get('min')}, median: {salary.get('median')}, max: {salary.get('max')}{fit_line}\n"
        f"Top skills: {', '.join(top_skills)}\n\n"
        f"Brief:\n{brief_md}"
    )
    msgs: list[dict] = [{"role": "system", "content": system}]
    for past in (history or []):
        msgs.append({"role": "assistant", "content": past})
    msgs.append({"role": "user", "content": raw})
    return msgs


def resume_analysis_prompt(resume_text: str) -> str:
    return f"Extract a structured professional profile from this resume:\n\n{resume_text[:3000]}"


def check_clarity_prompt(raw: str, current_title: str, locations: list) -> str:
    ctx = f" (Resume: title='{current_title}', locations={locations})" if current_title else ""
    return (
        f"Job search message: \"{raw}\"{ctx}\n\n"
        "Does it specify a job role? A location/remote preference? "
        "If either is missing, write 1–3 short clarifying questions."
    )


def plan_search_prompt(raw: str, answers: list[str], profile: dict | None) -> str:
    parts = [f"Request: {raw}"]
    if answers:
        parts.append(f"Answers: {' | '.join(answers)}")
    if profile:
        parts.append(
            f"Resume: title={profile.get('current_title')}, "
            f"skills={profile.get('top_skills', [])[:5]}, "
            f"locations={profile.get('locations', [])}"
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
