"""
Job-search tool wrappers.

Primary source  : Adzuna  (ADZUNA_APP_ID + ADZUNA_APP_KEY)
Secondary source: Jooble  (JOOBLE_API_KEY) — optional
"""
import os
import logging
from typing import Optional

import httpx

from app.locations import ADZUNA_COUNTRIES, resolve_country

logger = logging.getLogger(__name__)

ADZUNA_BASE = "https://api.adzuna.com/v1/api/jobs"
JOOBLE_BASE = "https://jooble.org/api"




# ---------------------------------------------------------------------------
# Adzuna
# ---------------------------------------------------------------------------

def search_adzuna(
    what: str,
    where: str = "",
    country: str = "",
    what_or: Optional[str] = None,
    title_only: bool = False,
    what_exclude: Optional[str] = None,
    results_per_page: int = 20,
    page: int = 1,
) -> list[dict]:
    """
    Search Adzuna for job postings.

    Parameters
    ----------
    what             : keywords / job title
    where            : city or region (optional — omit for country-wide)
    country          : two-letter Adzuna country code hint (e.g. "in", "gb")
    what_or          : alternate titles (OR logic)
    title_only       : match job title only
    what_exclude     : terms to exclude
    results_per_page : max 50
    page             : pagination
    """
    app_id  = os.getenv("ADZUNA_APP_ID",  "")
    app_key = os.getenv("ADZUNA_APP_KEY", "")

    if not app_id or not app_key:
        logger.warning("Adzuna credentials not set")
        return []

    if not what.strip():
        logger.warning("search_adzuna called with empty 'what'")
        return []

    country_code, city = resolve_country(where, country)

    params: dict = {
        "app_id":           app_id,
        "app_key":          app_key,
        "results_per_page": min(results_per_page, 50),
        "what":             what,
    }
    if city:
        params["where"] = city
    if what_or:
        params["what_or"] = what_or
    if title_only:
        params["title_only"] = what
    if what_exclude:
        params["what_exclude"] = what_exclude

    url = f"{ADZUNA_BASE}/{country_code}/search/{page}"
    logger.info("Adzuna → %s  params=%s", url, {k: v for k, v in params.items() if k not in ('app_id','app_key')})

    try:
        with httpx.Client(timeout=15) as client:
            response = client.get(url, params=params)
            response.raise_for_status()
            results = response.json().get("results", [])
            logger.info("Adzuna ← %d results", len(results))
            return results
    except httpx.HTTPStatusError as e:
        logger.error("Adzuna HTTP error %s: %s", e.response.status_code, e.response.text[:200])
        return []
    except Exception as e:
        logger.error("Adzuna request failed: %s", e)
        return []


# Jooble (optional second source)


def _normalise_jooble(job: dict) -> dict:
    """
    Map a Jooble job dict to the same shape as an Adzuna result so the
    rest of the pipeline (dedupe, analyse, write_brief) works uniformly.

    Jooble fields:  title, location, salary, snippet, link, updated, company
    Adzuna fields:  title, location.display_name, salary_min, salary_max,
                    description, redirect_url, company.display_name, id
    """
    return {
        "id":          job.get("id", job.get("link", "")),
        "title":       job.get("title", ""),
        "description": job.get("snippet", ""),
        "redirect_url": job.get("link", ""),
        "location":    {"display_name": job.get("location", "")},
        "company":     {"display_name": job.get("company", "")},
        "salary_min":  job.get("salary") or None,
        "salary_max":  job.get("salary") or None,
        "_source":     "jooble",
    }


def search_jooble(
    keywords: str,
    location: str = "",
    page: int = 1,
) -> list[dict]:
    """Search Jooble. Returns [] if JOOBLE_API_KEY is not set."""
    api_key = os.getenv("JOOBLE_API_KEY", "")
    if not api_key:
        return []

    if not keywords.strip():
        return []

    try:
        with httpx.Client(timeout=15) as client:
            r = client.post(
                f"{JOOBLE_BASE}/{api_key}",
                json={"keywords": keywords, "location": location, "page": page},
            )
            r.raise_for_status()
            jobs = r.json().get("jobs", [])
            logger.info("Jooble ← %d results", len(jobs))
            return [_normalise_jooble(j) for j in jobs]
    except Exception as e:
        logger.error("Jooble request failed: %s", e)
        return []
