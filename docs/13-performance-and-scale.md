# 13 · Performance and scale

Goal: conversations that feel instant for **thousands of concurrent learners**. Two rules drive the design:
1. **Do nothing on the hot path that can be done before or after it.**
2. **Never wait for the whole answer:** stream everything (feedback → first sentence → rest).

## 1. Latency budget for one spoken turn

```
learner stops talking
 ├─ endpointing (on device)          800 ms  (1100 ms for A1–A2: beginners pause mid-sentence)
 ├─ network to backend → AI          20–60 ms (India region)
 ├─ AI service: feedback event       ~3 ms   rules + goals, before any model call
 ├─ model: first sentence            300–900 ms (GPU / hosted; offline mode ~2 ms)
 └─ device TTS starts                50–150 ms
 ≈ 1.2–2.0 s from "stopped talking" to "hearing the reply" (ChatGPT-voice territory)
```
The orb reacts **immediately**: it switches to "thinking" the moment the endpoint fires, and the correction pop-up
shows from the `feedback` event before the model has produced a word. Perceived latency is lower than measured.

## 2. Measured on the prototype (laptop, offline model, HTTP through uvicorn)

| Operation | p50 | p95 |
|---|---|---|
| Speaking turn → `feedback` event | 3.4 ms | 4.4 ms |
| Speaking turn → first `sentence` (offline provider, simulated typing delay) | 86 ms | 89 ms |
| Course-material search (hybrid, 25 chunks) | 1.5 ms | 2.1 ms |
| Learner Memory profile | 1.8 ms | 2.1 ms |
| Seeding 26 real sessions through the engines | 0.3 s total | n/a |

With a real model, model time dominates everything else by roughly 100×, so the service overhead is negligible.

## 3. What makes it fast (and where it lives in the code)

| Technique | Where | Effect |
|---|---|---|
| On-device VAD + endpointing, hands-free | `demo/voice.js` | No push-to-talk; turn ends 0.8 s after speech, not after a long timeout |
| Instant `feedback` event before the model | `speaking/engine.learner_turn_stream` | Correction + goals in ~3 ms |
| Sentence streaming (`sentence` events) | `speaking/engine._pop_sentences` | TTS starts on sentence 1 while 2 is generated |
| Barge-in (talk over the AI) | `voice.js → interrupt()` + `AbortController` | Stops TTS and the server stream at once; next prompt says "interrupted" |
| Retrieval index in memory | `knowledge/retriever.TutorIndex` | One matrix-vector product + inverted-index BM25; no DB scan per question |
| Versioned cache invalidation | `tutors.kb_version` | Every worker sees new uploads with one PK lookup |
| Memory profile = 3 aggregate queries | `memory/store.profile` | No N+1 (asserted in `tests/test_v02.py`) |
| Cached prompt brief per learner | `store.memory_brief_for_prompt` | Usually zero memory queries per turn; invalidated on write |
| Rules before LLM | `memory/rules_de.py` | Mistake detection ~0.2 ms, no model call |
| Deterministic test grading | `assessment/engine` | A full test graded in a few ms |
| Composite indexes | `db.py` | `(tenant, student, language, created_at)`, `ref_id`, `(tenant, student, started_at)` |

## 4. Scaling to thousands of concurrent learners

| Layer | Prototype | Production |
|---|---|---|
| AI service | 1 uvicorn process | Stateless containers (2–N) behind the private LB, autoscale on CPU + open streams |
| Database | SQLite | PostgreSQL + pgvector (HNSW), RLS; read replica for analytics |
| Caches | in-process dicts | Redis (memory brief, tutor→course map); in-process retrieval index stays (rebuild ≈ ms) |
| Real-time memory events | in-process pub/sub | Redis Pub/Sub, channel `mem:{tenant}:{student}` (same `events.publish` API) |
| Background work | asyncio task | Queue (Redis + arq/Celery): ingestion, LLM deep analysis, reports |
| LLM serving | OpenAI API | OpenAI API with a higher usage tier (rate limits per minute), retries with backoff, per-tenant budgets |
| Voice | Browser/device STT + TTS | Same (free, scales with users' devices); optional server voice later |

**Capacity rule of thumb:** a speaking learner sends a turn about every 10–15 s, so 1,000 concurrent speakers
generate about 70–100 requests/s with short outputs (≤120 tokens). With the OpenAI API there are no GPUs to run; the limit
is your account's **rate limits** (requests and tokens per minute), which rise with the usage tier. Check the limits for
the chosen model, request a higher tier before launch, and **load-test** (k6 or Locust against `/turns/stream`,
watching p95 first-sentence latency and HTTP 429s). Concurrent ≠ registered: 10,000 students typically means a few
hundred concurrent at peak.

**Open connections:** SSE streams are cheap (async, about 1 coroutine each). Uvicorn with `--workers N` and
`--limit-concurrency` handles thousands per container; the LB idle timeout must exceed the 15 s heartbeat.

## 5. Cost control
* Rules + deterministic tests + cached briefs mean many interactions need **no model call** at all.
* Short outputs for speech (`max_tokens=120`), max 2 sentences per spoken turn.
* `STUDENT_DAILY_MESSAGE_LIMIT`, usage metering per tenant/feature (`/v1/admin/usage`) for per-plan quotas.
