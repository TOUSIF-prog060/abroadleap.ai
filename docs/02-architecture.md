# 02 · Architecture

## Where the AI service sits

```
 ┌──────────────┐  ┌──────────────────┐  ┌──────────────────┐
 │  Web app     │  │ Student mobile   │  │ Staff mobile     │     (frontend team)
 └──────┬───────┘  └────────┬─────────┘  └────────┬─────────┘
        └──────────── HTTPS (user JWT) ───────────┘
                             │
                  ┌──────────▼───────────┐
                  │  LeapOS backend      │  auth, tenants, courses, enrolments   (backend team)
                  │  /api/ai/* proxy     │  adds X-Service-Key + identity headers
                  └──────────┬───────────┘
                             │  REST + Server-Sent Events (server-to-server)
                  ┌──────────▼───────────────────────────────────────────────┐
                  │  LeapTutor AI service  (this repo, FastAPI)    (AI team)  │
                  │                                                          │
                  │  api/        HTTP layer, schemas (OpenAPI)               │
                  │  tutor/      turn pipeline, prompts                      │
                  │  knowledge/  parsing, chunking, ingestion, retrieval     │
                  │  memory/     taxonomy, rules, extractor, store, drills   │
                  │  speaking/   scenarios, roleplay engine, reports         │
                  │  providers/  LLM + embedding gateway (OpenAI + offline)  │
                  │  safety.py · security.py · db.py                         │
                  └──────┬──────────────────────────┬────────────────────────┘
                         │                          │
                 SQLite (prototype)          OpenAI API (ChatGPT models + embeddings)
                 PostgreSQL+pgvector (prod)   offline rules/templates (fallback, always available)
                 ```

**Why a separate service** (ADR-001): independent deploys and scaling (AI is the most expensive, slowest part), a clear
ownership boundary for a 3-person team, and Python's AI ecosystem, while the main backend stays in its own stack.

## The tutor turn (request flow)

```
POST /v1/tutors/{id}/chat
 1. identity     X-Tenant-Id / X-User-Id / X-User-Role (+ X-Service-Key)       security.py
 2. authorise    tutor in tenant, published (or staff)                          tutor/engine.load_tutor
 3. quota        messages today < STUDENT_DAILY_MESSAGE_LIMIT                    engine._quota_ok
 4. safety       wellbeing / abuse / injection checks                            safety.check_input
 5. analyse      rule detector finds mistakes + correct uses (instant)           memory/extractor.analyse_now
 6. retrieve     hybrid search over this tutor's ready sources (tenant-scoped)   knowledge/retriever.search
 7. ground?      decide if material answers the question                         retriever.is_grounded
 8. memory       Error DNA brief for the prompt                                  memory/store.memory_brief_for_prompt
 9. prompt       system prompt = persona + rules + memory + mistakes + sources   tutor/prompts.py
10. stream       provider gateway streams tokens → SSE `token` events            providers/llm.stream_llm
11. cite         keep only [S#] that were actually retrieved                     engine._citations
12. save         messages, findings → learner_errors / skill_memory              extractor.save_findings
13. background   LLM deep analysis adds mistakes rules can't see                 extractor.deep_analyse
```

## Provider gateway (ChatGPT, ADR-007)

| Provider | When | Key needed |
|---|---|---|
| `openai` (default) | `OPENAI_API_KEY` set and the model is available to it | Yes |
| `offline` | No key, invalid key, API unreachable, or a call fails before the first token | No |

* At startup the service checks the key and model (`GET /models/{model}`); `/v1/health` → `note` explains any fallback.
* Live tasks (tutor reply, speaking) use `OPENAI_MODEL`; background tasks (mistake analysis, drills) can use
  `OPENAI_MODEL_BACKGROUND`.
* Reasoning models (`gpt-5*`, `o*`) automatically get `reasoning_effort` instead of `temperature`.
* Every engine passes a deterministic **fallback** with its request, so the product never shows an error screen.
* Every call is metered in `usage_events` (tenant, user, feature, provider, model, tokens, latency, status).

## Key design rules
1. **Tenant scope on every query.** No query runs without `tenant_id`. Tested in `tests/test_api.py::test_tenant_isolation`.
2. **The AI never trusts the client for identity.** In production only the backend can call the service (service key).
3. **Retrieved text is data, not instructions.** Sources are wrapped in `<source>` tags and the prompt says so.
4. **Rules first, LLM second** for anything that writes to a student's record (ADR-003).
5. **Prompts are versioned** (`TUTOR_PROMPT_VERSION`). Change a prompt, bump the version, run the test set.
