# 11 · Roadmap: prototype to production

## Phase 0: Prototype ✅ (this release, v0.1.0)
Tutor chat with RAG and citations, Learner Memory with drills, Speaking Room, Tutor Studio, Class Insights,
offline/Ollama/OpenAI-compatible providers, 35 tests, documentation.

## v0.2 ✅ (this release)
Voice orb with streaming + barge-in, real-time and episodic memory, conversation history, practice tests,
expanded reference data (11 rules, 17 patterns, 48 questions, 8 scenarios, 18 lessons), performance layer, 59 tests.

## v0.3 ✅
Switched the AI model to ChatGPT via the OpenAI API (ADR-007); Ollama removed; offline fallback kept.

## Phase 1: Integration (2–3 weeks)
* Backend proxy `/api/ai/*` with JWT → identity headers; `SERVICE_KEY` on.
* Course enrolment enforcement (`X-Course-Ids`).
* Mobile screens (frontend team) on the same API: chat (SSE), memory, drills, speaking with device STT/TTS.
* LMS hook: homework and test submissions → `POST /v1/memory/{student}/analyse`.
* Move to PostgreSQL + pgvector, Redis (cache + memory event pub/sub), background queue for ingestion and deep analysis.
* `DELETE /v1/memory/{student_id}` for data-deletion requests; escalation webhook for the staff app.

## Phase 2: Quality (3–4 weeks)
* Golden question sets per course; retrieval and answer evals in CI; prompt versioning with rollback.
* Tutor versions (immutable publish) and teacher review of disputed corrections.
* More rule patterns (adjective endings, separable verbs, Wechselpräpositionen, word order in subordinate clauses).
* Quality dashboard: thumbs, escalation rate, "not grounded" rate, latency, cost per active learner.

## Phase 3: Differentiators (4–6 weeks)
* Teacher-authored speaking scenarios and Ausbildung/nursing job-interview packs.
* Server-side voice: faster-whisper + Piper/XTTS via LiveKit; real pronunciation scoring.
* English/IELTS language pack (taxonomy + rules + writing evaluator).
* Memory-driven study plan: weekly plan generated from the Error DNA and the course syllabus.
* Parent/teacher weekly memory digest.

## Open decisions for the client
1. Hosting: GPU server for local models vs. paid API (cost per active student per month).
2. Can teachers read students' AI chats? (privacy notice and consent)
3. Data retention periods for transcripts and audio.
