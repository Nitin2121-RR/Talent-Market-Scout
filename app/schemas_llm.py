"""
Pydantic output schemas for LangChain structured output.

Each schema maps to exactly one LLM call in nodes.py.
The LLM is constrained to these shapes natively via
llm.with_structured_output(Schema) — no JSON prompting needed.
"""
from typing import Literal, Optional
from pydantic import BaseModel, Field


class IntentOutput(BaseModel):
    """classify_intent — search | general | both_required."""
    intent: Literal["search", "general", "both_required"] = Field(
        description=(
            "'search' — user wants live job postings only. "
            "'general' — career/salary/resume advice, no live search needed. "
            "'both_required' — user wants advice AND live market data together "
            "(e.g. 'what jobs suit me and what do they pay in London')."
        )
    )
    reason: str = Field(description="One sentence explaining the classification.")


class ResumeProfile(BaseModel):
    """resume_analysis — structured profile extracted from resume text."""
    name:          str       = Field(default="",  description="Candidate full name.")
    current_title: str       = Field(default="",  description="Most recent job title.")
    years_exp:     int       = Field(default=0,   description="Approximate years of experience.")
    top_skills:    list[str] = Field(default_factory=list, description="Top 5–8 technical skills.")
    industries:    list[str] = Field(default_factory=list, description="Industries worked in.")
    locations:     list[str] = Field(default_factory=list, description="Cities or countries mentioned.")
    summary:       str       = Field(default="",  description="Two-sentence professional summary.")


class ClarityCheck(BaseModel):
    """check_clarity — LLM decides if role + location are present."""
    has_role:     bool      = Field(
        description="True if the user has specified a job role or skill set."
    )
    has_location: bool      = Field(
        description="True if the user has specified a location, city, country, or remote preference."
    )
    questions:    list[str] = Field(
        default_factory=list,
        description=(
            "1–3 short clarifying questions when role or location is missing. "
            "Empty list if both are present."
        )
    )


class SearchPlan(BaseModel):
    """plan_search — structured Adzuna search parameters."""
    what:             str           = Field(
        description="Primary job title or keywords to search."
    )
    what_or:          Optional[str] = Field(
        default=None,
        description="Alternate titles (space-separated, OR logic)."
    )
    title_only:       bool          = Field(
        default=False,
        description="Restrict match to job title field only."
    )
    what_exclude:     Optional[str] = Field(
        default=None,
        description="Terms to exclude from results."
    )
    where:            str           = Field(
        default="",
        description="City or region. Empty string for country-wide or remote search."
    )
    country:          str           = Field(
        default="us",
        description=(
            "Two-letter Adzuna country code. "
            "Supported: us gb au ca in de fr nl sg nz za br at be mx pl."
        )
    )
    remote:           bool          = Field(
        default=False,
        description="True if the user explicitly wants remote roles."
    )
    results_per_page: int           = Field(
        default=20,
        description="Number of results to fetch (max 50)."
    )
