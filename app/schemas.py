"""
Pydantic request / response schemas for the Talent Market Scout API.
"""
from typing import Optional
from pydantic import BaseModel, Field
from enum import Enum


# ---------------------------------------------------------------------------
# Intent
# ---------------------------------------------------------------------------

class IntentResult(BaseModel):
    intent: str
    intent_reason: str


# ---------------------------------------------------------------------------
# Run request
# ---------------------------------------------------------------------------

class RunRequest(BaseModel):
    """Body for POST /api/runs (JSON portion; resume is a separate form field)."""
    message: str = Field(..., description="The user's natural-language query.")
    thread_id: Optional[str] = Field(
        None,
        description="Existing thread ID to continue a conversation. Omit to start a new one.",
    )
    # Optional job-search filters the user can supply directly
    what_or: Optional[str] = Field(None, description="Alternate job titles (OR logic).")
    title_only: Optional[bool] = Field(None, description="Restrict match to job title only.")
    what_exclude: Optional[str] = Field(None, description="Terms to exclude from results.")


# ---------------------------------------------------------------------------
# Run response statuses
# ---------------------------------------------------------------------------

class RunStatus(str, Enum):
    needs_input = "needs_input"   # agent paused, awaiting user answer
    done = "done"                 # run completed successfully
    answered = "answered"         # user answered a clarifying question
    declined = "declined"         # user declined to answer / out of scope


class RunResponse(BaseModel):
    thread_id: str
    status: RunStatus
    answer: Optional[str] = None
    clarification_questions: Optional[list[str]] = None
    postings_count: Optional[int] = None


# ---------------------------------------------------------------------------
# Resume upload
# ---------------------------------------------------------------------------

class ResumeUploadResponse(BaseModel):
    thread_id: str
    status: RunStatus
    answer: Optional[str] = None
