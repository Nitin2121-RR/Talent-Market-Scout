# Talent Market Scout — Architecture Write-Up

## Overview

Talent Market Scout is a FastAPI application backed by a LangGraph agent that answers job-market queries with live data. Users interact via a chat UI or the REST API; the agent fetches live postings, computes salary statistics, and returns a structured brief.

---

## Architecture

```
Browser / API Client
        │
        ▼
   FastAPI (main.py)
        │
   ┌────┴────────────────────┐
   │  Routers                │
   │  ├─ /api/health         │
   │  ├─ /api/runs           │
   │  └─ /api/preferences    │
   └────┬────────────────────┘
        │
        ▼
  LangGraph Agent (graph.py)
        │
   ┌────▼─────────────────────────────────────────┐
   │  intake → classify_intent                    │
   │                │                             │
   │        ┌───────┼──────────────┐              │
   │        ▼       ▼              ▼              │
   │   search_jobs  general   out_of_scope        │
   │        │       │              │              │
   │  check_clarity answer_general decline        │
   │        │                                     │
   │   ┌────┴────┐                                │
   │   ▼         ▼                                │
   │ clarify  plan_search                         │
   │ (pause)      │                               │
   │          fetch_postings                      │
   │              │                               │
   │       ┌──────┴──────┐                        │
   │       ▼             ▼                        │
   │    no_data       analyse                     │
   │                     │                        │
   │                 write_brief                  │
   └─────────────────────────────────────────────┘
```

---

## Key Components

### FastAPI (`app/main.py`)
Sets up the application with a lifespan context that initialises two LangGraph singletons:
- **MemorySaver** — persists conversation checkpoints keyed by `thread_id`, enabling multi-turn conversations.
- **InMemoryStore** — persists user preferences across threads.

### LangGraph Graph (`app/graph.py`)
A directed graph of nodes connected by conditional edges. Intent routing happens after `classify_intent`; the agent can pause at `clarify` and resume when the user answers.

### Nodes (`app/nodes.py`)
Each node is a pure function `(state) → partial_state`. Nodes share a single `ChatOpenAI` instance. Key nodes:

| Node | Responsibility |
|------|---------------|
| `intake` | Normalise defaults |
| `classify_intent` | LLM JSON classification → intent + reason |
| `answer_general` | Non-search career Q&A |
| `decline` | Polite out-of-scope refusal |
| `check_clarity` | Decide if clarification is needed |
| `clarify` | Emit questions, pause graph (interrupt) |
| `plan_search` | Extract structured search params from conversation |
| `fetch_postings` | Call Adzuna (+ optional Jooble) |
| `analyse` | Dedupe, salary stats, confidence, resume fit |
| `write_brief` | LLM-authored Markdown brief |
| `no_data` | Zero-results handling |

### Tools (`app/tools.py`)
Thin `httpx` wrappers around Adzuna and Jooble APIs. Adzuna is required; Jooble activates only when `JOOBLE_API_KEY` is set.

### Stats (`app/stats.py`)
Pure-Python functions — no external dependencies beyond the stdlib `statistics` module. Testable without network access.

### Resume (`app/resume.py`)
Extracts plain text from PDF (pdfminer.six), DOCX (python-docx), or TXT files. Used by `analyse` to compute a resume fit score.

### Guardrails (`app/guardrails.py`)
Defines the topic scope, the system prompt for general answers, and an `is_in_scope` helper that uses a single LLM call to classify whether a message belongs to the job-market domain.

---

## Human-in-the-Loop

The agent pauses at the `clarify` node when a query lacks enough detail (role, location). The router returns `status=needs_input` and a list of questions. The client then `POST /api/runs/{thread_id}/resume` with the user's answers; the graph resumes at `plan_search`.

---

## Data Flow — Search Path

1. User sends a message → `POST /api/runs`
2. `intake` normalises state; `classify_intent` returns `search_jobs`
3. `check_clarity` decides the query is clear enough
4. `plan_search` extracts `{what, where, what_or, ...}` from the conversation
5. `fetch_postings` calls Adzuna; results stored in `state.postings`
6. `analyse` dedupes, computes salary stats and confidence score, optionally scores resume fit
7. `write_brief` asks the LLM to format a Markdown brief
8. API returns `{status: done, answer: "# Market Brief…", postings_count: N}`

---

## Limitations

- **In-memory persistence only** — MemorySaver and InMemoryStore are reset on restart. Swap for Redis/PostgreSQL backends for production.
- **Adzuna coverage** — varies by country; best for US, GB, AU, CA.
- **Rate limits** — Adzuna free tier is limited; add retry/back-off for production.
- **LLM costs** — every run makes 2–4 LLM calls. Cache `classify_intent` results for identical queries to reduce costs.
- **Resume parsing** — complex multi-column PDFs may extract poorly with pdfminer.six.
