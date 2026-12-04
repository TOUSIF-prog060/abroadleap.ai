# Changelog

## [0.3.1] - 2026-12-04 · Client requirements alignment
### Added
- `docs/client-requirements/SKILL.md`: client AI requirements distilled from the 5 client documents (IDs, tiers,
  red lines, API/entity names, conflicts). `docs/14-requirements-traceability.md`: status of every requirement.
- Acceptance tests named after the client criteria AI-AC-01 to AI-AC-04 (incl. cross-tenant prompt-injection test).
- `handover_offered` and `ai_generated` in chat responses; "AI-generated" label and handover button in the demo;
  AI disclosure in the Speaking Room.
### Changed
- AI-written drills are off by default (`AI_GENERATED_DRILLS=false`): AI-FR-07 requires human approval first.
- Integration guide follows the client's stack: Flutter mobile app, role-area web panels.

## [0.3.0] - 2026-12-04 · ChatGPT
### Changed
- AI model provider is now **ChatGPT via the OpenAI API** (`OPENAI_MODEL`, default `gpt-4.1-mini`); embeddings use
  `text-embedding-3-small`. Ollama support and the Ollama Docker service were removed (ADR-007, supersedes ADR-002).
- Reasoning models (`gpt-5*`, `o*`) handled automatically (`reasoning_effort`, `max_completion_tokens`).
- Optional `OPENAI_MODEL_BACKGROUND` for mistake analysis and drill generation.
- `/v1/health` → `note` explains why the service is offline (missing/invalid key, no quota, model not available).
- Demo badge shows **ChatGPT · <model>**; setup, architecture, scale and integration docs updated.

## [0.2.0] - 2026-12-04 · Conversation, real-time memory, tests
### Added
- **Voice orb** conversation mode: hands-free, on-device VAD + adaptive endpointing, audio-reactive orb with 5 states,
  sentence-by-sentence speech, barge-in, teacher-like silence nudges, latency meter, TTS watchdog (`demo/voice.js`).
- `POST /v1/speaking/sessions/{id}/turns/stream`: instant `feedback` event, then `sentence` events.
- **Real-time Learner Memory**: event bus + `GET /v1/memory/{id}/stream` (SSE); live activity feed in the UI.
- **Episodic memory**: recent sessions in tutor/speaking prompts, "Welcome back" on new conversations,
  `GET /v1/memory/{id}/journey`, past conversations list + resume (`/v1/conversations`), conversation titles.
- **Practice tests** module (`app/assessment/`): 48-question bank, adaptive/lesson/level tests, memory updates with
  before/after mastery; Practice Tests screen.
- Reference data: 4 new rules (verb-final, separable verbs, modal + infinitive, age), 4 new patterns (17 total,
  49 drill items), Lektion 11–18 + Ausbildung guide, 4 new scenarios, 8 seeded students with 26 engine-generated sessions.
- Docs 12 (integration guide) and 13 (performance and scale), ADR-005, ADR-006, Dockerfile, docker-compose.
### Changed
- Retrieval uses an in-memory per-tutor index (matrix + inverted BM25) with `kb_version` invalidation.
- Memory profile is 3 aggregate queries (was ~3 per skill); prompt brief cached per learner.
- Prompt `tutor_v2` (episodic memory). Offline provider delay configurable. Schema migrations for older local DBs.

## [0.1.0] - 2026-12-04 · Prototype
### Added
- AI service (FastAPI) with tenant-scoped SQLite storage and OpenAPI contract at `/docs`.
- Provider gateway: Ollama, OpenAI-compatible, offline fallback; usage metering.
- Knowledge: upload .md/.txt/.pdf/.docx, structure-aware chunking, hybrid retrieval (vectors + BM25 + RRF), grounding check, citations.
- Tutor chat: streaming SSE + sync endpoint, Socratic prompt, teacher instructions, preview mode, feedback, ask-my-teacher escalations.
- **Learner Memory**: error taxonomy, German rule detector (7 patterns + correct-use detection), background LLM detector,
  Error DNA (mastery, trend, channels, review schedule), personal drills from the learner's own sentences, class insights,
  LMS analyse hook.
- Speaking Room: 4 scenarios with goals, recasts, session report, pronunciation check; browser voice in the demo.
- Demo UI: student chat, speaking room, learner memory, tutor studio, class insights.
- Seed data (tenant `germanleap`), 35 automated tests, documentation set and ADR-001 to ADR-004.
