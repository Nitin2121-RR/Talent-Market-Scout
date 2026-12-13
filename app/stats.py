"""
Statistical helpers for job postings.
"""
from typing import Any
import statistics


def dedupe(postings: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Remove duplicates by Adzuna id, falling back to (title, company)."""
    seen: set = set()
    unique: list[dict[str, Any]] = []
    for p in postings:
        key = p.get("id") or (
            p.get("title", "").lower(),
            p.get("company", {}).get("display_name", "").lower(),
        )
        if key not in seen:
            seen.add(key if isinstance(key, str) else str(key))
            unique.append(p)
    return unique


def _parse_salary(value) -> float | None:
    """Convert a salary value to float.
    Handles plain numbers, '$105.9k', '105,000', etc.
    Returns None if unparseable.
    """
    if value is None:
        return None
    s = str(value).strip().replace(",", "").replace("$", "").replace(" ", "")
    # handle 'k' / 'K' suffix  e.g. '105.9k' → 105900
    if s.lower().endswith("k"):
        try:
            return float(s[:-1]) * 1_000
        except ValueError:
            return None
    try:
        return float(s)
    except ValueError:
        return None


def salary_stats(postings: list[dict[str, Any]]) -> dict[str, Any]:
    """Min / max / median / mean from postings that expose salary fields."""
    salaries: list[float] = []
    for p in postings:
        low  = _parse_salary(p.get("salary_min"))
        high = _parse_salary(p.get("salary_max"))
        if low and high:
            salaries.append((low + high) / 2)
        elif low:
            salaries.append(low)
        elif high:
            salaries.append(high)

    if not salaries:
        return {"count": 0, "min": None, "max": None, "median": None, "mean": None}

    return {
        "count":  len(salaries),
        "min":    min(salaries),
        "max":    max(salaries),
        "median": statistics.median(salaries),
        "mean":   statistics.mean(salaries),
    }


def confidence_score(postings: list[dict[str, Any]]) -> float:
    """0–1 quality score: 60% volume (capped at 50 postings), 40% salary coverage."""
    if not postings:
        return 0.0
    volume_score = min(len(postings) / 50, 1.0)
    with_salary  = sum(1 for p in postings if _parse_salary(p.get("salary_min")) or _parse_salary(p.get("salary_max")))
    salary_score = with_salary / len(postings)
    return round(0.6 * volume_score + 0.4 * salary_score, 2)
