# Changelog

## [0.7.0] - 2026-12-08 · Speaking Room: safety, limits, consent, settings, history
### Added
- Safety in voice (red line, AI-FR-08): every voice turn, every recognition alternative and the free-talk topic go
  through the same `check_input` as chat. Distress stops the roleplay, answers in English with the helpline, pauses
  the session (`paused_safety`, further turns get 409) and hands over to a human with the last 5 turns as context.
  New SSE event `safety` (`reason`, `escalated`, `message`). Injection notes reach the voice prompts and
  `clean_output` runs on every spoken sentence.
- `ai.safety.escalated` and `ai.usage.threshold_reached` events, written to a new `ai_events` outbox. Chat and voice
  use the same `escalate()`; escalations now carry `channel` (chat/voice), `speaking_session_id` and `context`.
- Usage limits (AI-FR-06, AI-AC-05): one daily counter for chat messages and voice turns; voice minutes per student
  per day (`STUDENT_DAILY_VOICE_MINUTES`, 30) and per tenant per month (`TENANT_MONTHLY_VOICE_MINUTES`, 3000);
  soft warning at `USAGE_SOFT_LIMIT_PCT` (80 %) as a `usage_warning` field, hard stop as 429
  `{code: "usage_limit", metric, message}`. Voice minutes are measured on the server clock (idle gaps capped at
  5 minutes), not from client timing. A hard stop mid-session ends the session and returns its report.
- Admin notifications: one per tenant, student, metric, level and period (`admin_notifications`), listed at
  `GET /v1/admin/notifications` and in the demo Insights tab. `GET /v1/admin/usage` shows voice minutes and
  `?by_user=true`.
- Voice consent (AI-FR-10): `GET/POST /v1/consents`, `DELETE /v1/consents/{type}`. Starting a voice session without
  active `voice_processing` consent returns 403 `{code: "consent_required", ...}`. Tenants can require guardian
  consent (`tenant_settings.voice_requires_guardian_consent`). The demo asks in plain language and offers withdrawal.
- Session settings: `duration_min` (1–30), `difficulty` (A1/A2/B1) and `topic` (free talk only) on
  `POST /v1/speaking/sessions`. The partner closes the scene when time is up and the report follows.
- Practice history: `GET /v1/speaking/sessions` (newest first, cursor pagination) and
  `GET /v1/speaking/sessions/{id}` (transcript and report; own sessions, or staff in the same tenant).
- 6 new test files (`test_v07_*.py`, 42 tests) named after the requirement they cover.
### Changed
- Input caps: `pronunciation-check` `target`/`heard` max 300 characters, each recognition alternative max 1000 (422).
- `tutor_escalations.tutor_id` and `conversation_id` are nullable (voice hand-overs have neither); existing
  databases are rebuilt automatically.
- The chat quota check moved to the shared `usage.enforce()`.
- Distress detection (chat and voice) also catches everyday phrasings such as "Ich will nicht mehr leben",
  "Ich möchte sterben" and "I want to die", without flagging sentences like "Ich kann in der Wohnung nicht mehr leben".

## [0.6.0] - 2026-12-06 · Roleplays that understand you, real-metrics reports, premium UI
### Added
- `speaking/roleplay.py`: roleplay understanding layer. Goals are matched without punctuation, umlauts or digits;
  questions are recognised without "?"; the best of the recogniser's alternatives is chosen; intents for
  repeat ("Wie bitte?"), stuck ("Ich weiß nicht"), English, greetings, thanks and goodbye. The offline partner
  recasts mistakes, offers an example sentence when you are stuck, and no longer asks for a greeting mid-scene.
- 4 new scenes: hotel check-in (A1), asking for directions (A1), pharmacy (A2), small talk with a colleague (B1).
  12 roleplays in total, each with an icon, a duration and an example sentence per goal.
- `speaking/report.py`: report built from recorded data. Mistakes by type with the rule and an example,
  error-free sentences, mistakes per 100 words, words per minute, response time, German share, help requests,
  goals, a turn-by-turn review, "fix next", and a comparison with your last session of the same scene.
  Per-turn data is stored in `speaking_turns.meta` (migrated automatically).
- Turn timing (`speech_ms`, `wait_ms`) is sent by the browser; scene phrases are given to the recogniser as hints.
### Changed
- Faster end of turn in roleplays (650 ms, or 800 ms for beginners).
- Demo UI redesigned: dark sidebar, illustrated teacher avatar, scenario cards with a level filter, and a new
  report layout.

## [0.5.0] - 2026-12-06 · Better listening, real corrections, faster turns
### Added
- `speaking/pronounce.py`: pronunciation engine. Word alignment that tolerates split/joined words, digits, umlaut
  spelling and extra words; German phonetic matching (Kölner Phonetik) so recogniser spelling noise is not a mistake;
  per-word status `ok` / `close` / `missed`; sound diagnosis (ch as sh/k, ü, ö, ä, ei/ie, w, z, sp/st, r, vowels,
  dropped final -e) with a spoken tip.
- Correction layer: the teacher says what it heard ("I heard ish, but it should be Ich"), gives the sound tip, says
  the word alone, then asks for the whole phrase again. A correct answer with one off sound gets a short polish.
- Up to 5 recognition alternatives per turn (`alternatives` on the turn and pronunciation-check endpoints); the
  check keeps the hearing closest to the target, the offline teacher tries them for questions too.
- Recognition hint: the practice phrase is passed to the browser (`SpeechRecognitionPhrase`) where supported.
- Saying the last phrase again unprompted is recognised and praised.
### Changed
- First try must be fully right (a wrong sound is corrected); from the second try one slip in 4+ words still passes.
### Performance
- Turn hand-off: all parts of a reply are queued in the speech engine at once, so there is no gap between English
  and German parts and listening starts the moment the AI stops (a soft chime marks "your turn").
- End of the learner's turn is timed by the on-device voice detector instead of the recogniser's late final result:
  0.65 s for questions, 0.25 s once the whole practice phrase has been heard (was 0.8 s / 1.0 s plus ~0.5 s).

## [0.4.2] - 2026-12-06 · Smarter offline teacher
### Added
- `speaking/phrasebook.json`: 123 everyday phrases (greetings, café, shopping, travel, directions, doctor, work and
  Ausbildung, feelings, time) with an English explanation of when to use each, pronunciation tips and follow-ups.
- `speaking/offline_teacher.py`: conversational offline teacher. Small talk (hello, how are you, thanks, bye, "this is
  hard", "who are you"), "again/slower", "what does X mean?", offers the natural next phrase ("say yes"), fuzzy and
  word-weighted matching that copes with garbled speech recognition.
- Teacher prompt: natural-conversation behaviour (answer the person first, vary praise, reassure, suggest next step).
### Changed
- "again" / "slower" while a phrase is pending repeats it instead of counting as a failed try.

## [0.4.1] - 2026-12-05 · Teacher is the voice agent, lower latency
### Changed
- Speaking Room opens on the teacher ("Start lesson"); the German-only roleplays moved below it. Users were picking
  "Free conversation" and getting German-only replies.
- Teacher prompt: explicit lesson flow (English explanation first, then German, then repeat) with a worked example,
  and guidance for garbled speech recognition. Static instructions first so OpenAI can cache the prompt prefix.
- Offline phrasebook replies follow the same flow (English lead-in per phrase).
### Performance
- One pooled keep-alive HTTPS client for OpenAI chat + embeddings (`providers/http.py`): no TLS handshake per reply
  or per search query.
- Teacher turns skip the book search while the learner is only repeating a phrase, and in offline mode.
- Faster end-of-turn detection in teacher mode: 0.8 s for English questions (was 1.1 s), 1.0 s for German repeats.
- Shorter replies (`max_tokens` 150, 3 sources). Demo assets are versioned (`?v=`) so browsers load new code.
### Removed
- Placeholder fields in the teacher's `feedback` event; unused helpers.

## [0.4.0] - 2026-12-05 · Voice teacher
### Added
- **Teacher mode** in the Speaking Room (`teacher` scenario): explains in English, says German phrases with a German
  voice, asks the learner to repeat, checks the attempt word by word and corrects with a sound tip (max 3 tries).
  Bilingual markup `<de>` / `<practice>`, listening language switches to German while a phrase is pending.
- Teacher mode teaches from the course books: `tutor_id` on `POST /v1/speaking/sessions`, hybrid search each turn,
  sources in the `feedback` event. Offline phrasebook when no model is connected.
- Session report: phrases said correctly and phrases to practise again.
- `scripts/ingest_books.py` + `ai-service/books/`: bulk-load PDFs/DOCX/MD/TXT into a tutor's library (`--reindex`
  after switching embedding model). Books are git-ignored.
- `speaking_sessions.state` column (auto-migrated). Tests: `tests/test_teacher.py`.
### Fixed
- Pinned `opentelemetry-api<1.46`: 1.46 changed `get_logger()` and broke every request on current FastAPI.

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
