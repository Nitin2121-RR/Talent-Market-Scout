# Talent Market Scout

An AI-powered job market intelligence tool that finds, analyses, and explains job postings relevant to your skills and goals.

## What it does

- Accepts a natural-language job search query (and optionally a resume)
- Classifies intent and routes through a LangGraph pipeline
- Fetches live job postings from Adzuna (and optionally Jooble)
- Deduplicates, scores, and analyses postings
- Returns salary stats, confidence scores, resume fit, and a structured brief
- Maintains short-term conversation memory within a session

## Local setup

1. **Clone the repo**

```bash
git clone <repo-url>
cd Taalent_market_scout
```

2. **Install dependencies**

```bash
pip install -r requirements.txt
```

3. **Configure environment**

```bash
cp .env.example .env
# Fill in your API keys
```

4. **Run the server**

```bash
uvicorn app.main:app --reload
```

5. Open `http://localhost:8000`

## API Keys

| Key | Source | Required |
|-----|--------|----------|
| `GEMINI_API_KEY` | https://aistudio.google.com/app/apikey | Yes (primary LLM) |
| `OPENAI_API_KEY` | https://platform.openai.com | No (fallback LLM) |
| `ADZUNA_APP_ID` | https://developer.adzuna.com | Yes |
| `ADZUNA_APP_KEY` | https://developer.adzuna.com | Yes |
| `JOOBLE_API_KEY` | https://jooble.org/api/about | No (second source) |

## Deploy to Render

The repo includes a `render.yaml` for one-click deployment.

**Steps:**

1. Push the repo to GitHub (make sure `.env` is in `.gitignore` — it is).
2. Go to [render.com](https://render.com) → **New** → **Blueprint** → connect your repo.
3. Render reads `render.yaml` automatically and creates the web service.
4. In the Render dashboard, go to **Environment** and set the secret keys:
   - `GEMINI_API_KEY`
   - `OPENAI_API_KEY` (optional)
   - `ADZUNA_APP_ID`
   - `ADZUNA_APP_KEY`
   - `JOOBLE_API_KEY` (optional)
5. Click **Deploy** — the service starts on the URL Render assigns.

> **Note:** Render's free tier spins down after inactivity. Use a paid instance type for always-on availability.

## Agent graph flow

```
                        ┌─────────┐
                        │  intake │
                        └────┬────┘
                             │
                    ┌────────▼────────┐
                    │ classify_intent │
                    └────────┬────────┘
                             │
              ┌──────────────┼──────────────┐
           general      search /        both_required
              │          both_required       │
              │              │               │
              │      ┌───────▼────────┐      │
              │      │ resume_analysis│      │
              │      └───────┬────────┘      │
              │              │               │
              │      ┌───────▼────────┐      │
              │      │ check_clarity  │      │
              │      └───┬───────┬────┘      │
              │        clear   needs          │
              │          │   clarification   │
              │          │       │           │
              │          │  ┌────▼─────┐     │
              │          │  │ clarify  │⏸    │
              │          │  └────┬─────┘     │
              │          └───────▼           │
              │          ┌──────────────┐    │
              │          │ plan_search  │    │
              │          └──────┬───────┘    │
              │                 │            │
              │          ┌──────▼───────┐    │
              │          │fetch_postings│    │
              │          └──┬───┬───┬───┘    │
              │          zero thin  good     │
              │            │    │    │       │
              │            │  ┌─▼────┴─┐    │
              │            │  │ broaden │◄───┘ (max 2×)
              │            │  └────┬────┘    │
              │            │    zero/good    │
              │            │       │         │
              │       ┌────▼──┐  ┌─▼───────┐ │
              │       │no_data│  │ analyse  │ │
              │       │ brief │  └────┬─────┘ │
              │       └───┬───┘       │       │
              │           │     ┌─────▼──────┐│
              │           │     │ write_brief ││
              │           │     └──────┬──────┘│
              │           │            │        │
              │     both_required   search  both_required
              │           │            │        │
              │           └──────┐     │  ┌─────┘
              │                  ▼     │  ▼
              └─────────► answer_general ◄──────
                                  │
                          ┌───────▼────────┐
                          │  save_history  │
                          └───────┬────────┘
                                  │
                                 END
```

**Node responsibilities**

| Node | What it does |
|---|---|
| `intake` | Resets per-run counters |
| `classify_intent` | Routes to `general`, `search`, or `both_required` |
| `resume_analysis` | Extracts structured profile from uploaded resume |
| `check_clarity` | Checks if role + location are specified |
| `clarify` | Pauses graph (interrupt) until user answers questions |
| `plan_search` | Builds Adzuna/Jooble query parameters |
| `fetch_postings` | Calls both job APIs and deduplicates results |
| `broaden` | Relaxes search filters and retries (max 2×) |
| `analyse` | Computes salary stats, top skills, resume fit score |
| `write_brief` | Writes a Markdown market brief from analysis |
| `no_data_brief` | Returns a helpful fallback when zero postings found |
| `answer_general` | Answers with career advice, injecting history + live data if available |
| `save_history` | Polishes the draft into the final reply; appends it to conversation history |

## Project structure

```
app/
  main.py        FastAPI entry point
  graph.py       LangGraph graph construction
  nodes.py       All graph node implementations
  state.py       LangGraph state definition
  prompts.py     Prompt builders
  guardrails.py  System prompt / scope rules
  tools.py       Adzuna + Jooble API wrappers
  stats.py       Salary stats, dedup, confidence score
  resume.py      PDF / DOCX / TXT text extraction
  schemas.py     Pydantic request / response schemas
  schemas_llm.py Structured output schemas for LLM calls
  deps.py        FastAPI dependency injectors
  routers/
    health.py    GET /api/health
    runs.py      POST /api/runs, POST /api/runs/{id}/resume
static/
  index.html     Chat UI
render.yaml      Render deployment config
requirements.txt Python dependencies
```
