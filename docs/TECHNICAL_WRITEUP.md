# Talent Market Scout — Technical Write-Up

---

## 1. Architecture

### The graph and state

The agent runs as a **LangGraph `StateGraph`** compiled with a `MemorySaver` checkpointer. Every node is a pure function `(ScoutState) → partial_state`; LangGraph merges the partial return into the shared state dictionary after each node completes.

```
intake → classify_intent
              ├─ general        → answer_general ──────────────────────────┐
              ├─ search         → resume_analysis ──┐                      │
              └─ both_required  → resume_analysis ──┤                      │
                                                     ▼                      │
                                        check_clarity                       │
                                            ├─ clear       → plan_search    │
                                            └─ ambiguous   → clarify ⏸      │
                                                                ↓            │
                                                           plan_search       │
                                                           fetch_postings    │
                                                            ├─ thin → broaden (max 2×)
                                                            ├─ good → analyse → write_brief
                                                            └─ zero → no_data_brief
                                                                            │
                                                                   save_history → END
```

**`ScoutState`** is a `TypedDict` with `total=False`, so every field is optional — nodes only write what they touch. Two fields use LangGraph reducers:

| Field | Reducer | Purpose |
|---|---|---|
| `history` | `operator.add` | Accumulates final responses across conversation turns |
| `run_notes` | `operator.add` | Each node appends a trace line; never overwritten |

Everything else is last-write-wins. This matters for `response`: whichever branch runs last (write_brief, no_data_brief, or answer_general) owns the final reply.

### Why this structure

**Three intents, not two.** Most classification systems split on "search vs. not search," but users often want both: *"what data analyst jobs pay in Berlin, and should I apply given my background?"* Routing that to pure search drops the advisory answer; routing it to general drops the live data. The `both_required` intent runs the full search pipeline and then passes the populated `analysis` and `brief_md` into `answer_general`'s prompt, so the LLM answers with numbers it couldn't hallucinate.

**Broaden loop inside the graph, not outside it.** Rather than retrying at the API-wrapper level (invisible to the rest of the system), the `broaden` node runs as a named graph node with its own `run_notes` entry. The router checks `retry_count < 2`, which is visible in state and debuggable. Each pass relaxes the query in a specific, ordered way: first drop `title_only` and exclusions, then widen `results_per_page` to 50 and remove the `what_or` alternates. This keeps the logic explicit rather than buried in a loop.

**Single exit point.** Every path — general, search, both_required, no-data — eventually reaches `save_history → END`. This node polishes the draft against conversation history and appends the final reply to `history`. Centralising the polish step here means the multi-turn coherence check runs once regardless of which path produced the draft.

**Skill detection without an LLM call.** The `analyse` node counts skill tokens against job descriptions using a fixed vocabulary of 25 terms and Python's `Counter`. An LLM call here would add latency, cost, and nondeterminism to something that is essentially a word-frequency task. The token list is opinionated (mostly tech roles) but cheap to extend.

**Confidence score from first principles.** `confidence_score()` in `stats.py` is 60% volume (postings found, capped at 50) plus 40% salary coverage (fraction of postings with salary data). It uses no LLM and is fully testable. The choice to cap volume at 50 reflects the Adzuna free tier's practical ceiling; above that, more results don't meaningfully improve the brief.

---

## 2. Human-in-the-Loop

### Where the agent pauses

The graph pauses at exactly one node: **`clarify`**. It calls LangGraph's `interrupt()` with the list of questions produced by `check_clarity`, which checkpoints the graph mid-execution and raises an `Interrupt` exception that propagates up to the `ainvoke` call. The FastAPI endpoint catches this via the snapshot's `.next` attribute being non-empty and returns `status=needs_input` with the questions in the response body.

The `check_clarity` node decides to pause when **either** `has_role` or `has_location` is `False` in the LLM's `ClarityCheck` output — but only when no `answers` are already in state. This one-shot design means a resume upload can pre-populate `current_title` and `locations`, reducing unnecessary interruptions for users who provide context upfront.

### How resuming works

```
Client                        FastAPI                     LangGraph
  │                               │                           │
  │── POST /api/runs ─────────────▶│── ainvoke(initial state) ▶│
  │                               │                           │ (pause at clarify)
  │◀── {status: needs_input, ─────│◀── Interrupt raised ───────│
  │     questions: [...]}         │                           │
  │                               │                           │
  │── POST /api/runs/{id}/resume ─▶│── ainvoke(Command(resume=answer))
  │                               │                           │ (resumes at clarify)
  │◀── {status: done, answer} ────│◀── run completes ──────── │
```

The `/resume` endpoint calls `graph.ainvoke(Command(resume=message), config=_config(thread_id))`. LangGraph delivers the user's answer as the return value of the `interrupt()` call inside `clarify`, which appends it to `state["answers"]` and sets `needs_clarification=False`. The graph then continues from `clarify → plan_search`.

Crucially, `check_clarity` checks `if answers: return early` at the top. This prevents the graph from asking again on a second turn that reuses the same thread.

---

## 3. Failure Modes

These are real, observed or structurally inevitable problems — not theoretical edge cases.

### a. Intent misclassification compounds through every downstream node

`classify_intent` is a single LLM call with a short prompt. When it misroutes — e.g. classifying *"what does a staff engineer make in Seattle?"* as `general` instead of `both_required` — the agent gives salary advice from training data rather than fetching live numbers. The user gets an answer that sounds confident but may be 18 months stale. There is no confidence indicator in the `general` path to signal this.

### b. `plan_search` over-tunes the query

The LLM sometimes produces hyper-specific `what` strings like `"senior machine learning engineer fintech"` when `"machine learning engineer"` would retrieve far more postings. The broaden loop partially compensates, but it only relaxes API parameters (title\_only, exclusions, page size) — it does not shorten the keyword string. If the initial `what` is too narrow, all three attempts search with the same over-specific phrase and can still return zero results.

### c. Salary data is sparse and silently dropped

Adzuna does not require salary fields. In practice, 60–80% of postings on many Adzuna markets (especially India and Brazil) omit salary entirely. `salary_stats()` silently returns `None` medians when fewer postings have salary data, and `confidence_score` penalises this via the salary-coverage component — but the user sees a brief that simply lists `Salary — min: None, median: None` without any explanation of why. The `write_brief` prompt receives these `None` values and the LLM sometimes invents plausible-sounding salary ranges to fill the gap.

### d. The broaden logic is deterministic but naive

The two broaden passes apply fixed transformations: drop exclusions, increase page size, remove `what_or`. This works for simple over-filtering but misses the most common failure mode — a niche title with no Adzuna coverage. For *"prompt engineer"* in Brazil or *"devrel engineer"* in South Africa, the right action is to try an alternate title entirely (e.g. *"AI engineer"*, *"developer advocate"*), which requires another LLM call the current broaden node never makes.

### e. Jooble normalisation loses structured salary data

Jooble returns salary as a single unstructured string (e.g. `"$80,000 - $100,000 a year"` or `"Competitive"`). `_normalise_jooble()` assigns this string to both `salary_min` and `salary_max`. `_parse_salary()` in `stats.py` can handle `"$105.9k"` but not range strings or words. Jooble postings therefore almost never contribute to salary statistics — Jooble is effectively a posting-count booster only.

### f. Resume fit score is noisy

`analyse` sends the first 1,500 characters of the resume and 300-character snippets from the top 5 postings to the LLM and asks for a 0.0–1.0 decimal. The score is not grounded in a rubric, is sensitive to what happens to appear in the first 300 characters of each job description, and silently falls back to `None` on any exception. Users see a percentage (e.g. "75% fit") with no explanation, which can create false confidence or false discouragement.

### g. In-memory state resets on server restart

`MemorySaver` stores checkpoints in a plain Python dictionary. Any restart — a Render free-tier spin-down, a code deploy, a crash — wipes all conversation threads. A user mid-clarification loses their context and must start over with no explanation from the UI.

---

## 4. What's Next

### High-priority (correctness and reliability)

**Persistent checkpointing.** Replace `MemorySaver` with LangGraph's `AsyncPostgresSaver` or a Redis-backed checkpoint store. This survives restarts, enables resuming from any device, and unblocks horizontal scaling. The graph code doesn't change — only the dependency injected in `deps.py`.

**Smarter broadening with LLM-driven title expansion.** When the first two broaden passes still yield fewer than 5 results, ask the LLM for 2–3 semantically related alternate titles (e.g. *"ML engineer → AI engineer, applied scientist"*) and re-run `fetch_postings` with the new `what`. This handles niche-title zero-result cases that the current deterministic broadening cannot reach.

**Salary estimation with citation.** When Adzuna salary fields are missing, use the BLS Occupational Employment Statistics API (US) or Glassdoor's public salary data as a secondary source, clearly labelled as estimated / external. This prevents the LLM from hallucinating salary ranges for the write_brief prompt.

**Structured confidence explanation in the brief.** The `write_brief` prompt should include a natural-language confidence note: *"Based on 8 postings (60% with salary data) — treat salary figures as indicative."* This makes the confidence score's meaning visible to the user rather than hiding it as a decimal in internal state.

### Medium-priority (product completeness)

**Persistent user preferences.** The `main.py` lifespan already initialises an `InMemoryStore` (visible in the WRITEUP.md but not yet wired to nodes). Connecting this to a user-preferences node would let the agent remember a user's preferred locations, target seniority, and salary floor across sessions.

**Multi-turn clarification.** The current interrupt fires once and accepts a single free-text answer for all questions simultaneously. A better design would ask one question at a time, validate the answer (e.g. confirm the location is Adzuna-covered before proceeding), and retry on ambiguous input.

**Webhook / streaming response.** Long runs (3–4 LLM calls + 2 API calls) can take 8–15 seconds. Streaming partial results — first the intent classification, then the posting count, then the full brief — would significantly improve perceived responsiveness. LangGraph supports `astream_events` for this without graph changes.

**Richer skill taxonomy.** The 25-token skill list in `analyse` is tech-centric. For non-engineering roles (marketing, finance, healthcare), it returns empty `top_skills`. Replacing it with a role-aware lookup or an LLM-extracted skill list would make the agent genuinely useful outside software engineering.

### Longer-term

**Trend comparison across time.** Storing historical search results in a database would let the agent compare current demand to 3 or 6 months ago — a genuinely valuable signal that no existing job board surfaces clearly.

**Interview prep integration.** Given the job descriptions already in `state.postings`, generating targeted interview questions and skill-gap analysis for the uploaded resume is a natural next step that reuses almost all existing state.
