# 01 · Feature catalogue

Status: ✅ built in prototype · 🟡 partial · ⏳ planned

## A. Tutor chat
| ID | Feature | Status | Code | Notes |
|---|---|---|---|---|
| T1 | Streaming tutor replies (SSE) | ✅ | `app/tutor/engine.py`, `app/api/chat.py` | `meta` → `token`… → `done` events |
| T2 | Non-streaming JSON endpoint | ✅ | `app/api/chat.py` (`/chat/sync`) | For backend jobs and simple clients |
| T3 | Answers grounded in course material + `[S1]` citations | ✅ | `app/knowledge/retriever.py`, `app/tutor/prompts.py` | |
| T4 | "Not in your course notes" detection | ✅ | `retriever.is_grounded` | Threshold per embedding provider |
| T5 | Socratic teaching rules (hint ladder, no homework answers) | ✅ | `app/tutor/prompts.py` | Teacher instructions layered on top |
| T6 | Instant mistake detection + correction in the same reply | ✅ | `app/memory/rules_de.py`, `extractor.analyse_now` | Works offline |
| T7 | Ask-my-teacher escalation + teacher reply in the chat | ✅ | `engine.ask_teacher`, `/v1/escalations` | |
| T8 | Thumbs up/down feedback | ✅ | `/v1/messages/{id}/feedback` | Feeds the quality dashboard (planned) |
| T9 | Teacher preview chat (not saved to memory) | ✅ | `preview: true` | |
| T10 | Daily message quota per student | ✅ | `engine._quota_ok` | `STUDENT_DAILY_MESSAGE_LIMIT` |
| T11 | Tutor versioning (immutable published versions) | ⏳ | n/a | See roadmap |

## B. Knowledge (RAG)
| ID | Feature | Status | Code |
|---|---|---|---|
| K1 | Upload .md / .txt / .pdf / .docx | ✅ | `app/knowledge/parsing.py` |
| K2 | Structure-aware chunking (headings, atomic tables) | ✅ | `app/knowledge/chunker.py` |
| K3 | Hybrid search: vectors + BM25 + rank fusion | ✅ | `app/knowledge/retriever.py` |
| K4 | Duplicate upload detection (checksum) | ✅ | `app/knowledge/ingest.py` |
| K5 | Remove source → chunks removed | ✅ | `DELETE /v1/tutors/{id}/sources/{sid}` |
| K6 | Retrieval tester for teachers | ✅ | `GET /v1/tutors/{id}/search` |
| K7 | Re-index after switching embedding model | ✅ | `POST /v1/admin/reindex/{tutor_id}` |
| K8 | OCR for scanned PDFs | ⏳ | Flagged with a clear error today |

## C. Learner Memory (signature)
| ID | Feature | Status | Code |
|---|---|---|---|
| M1 | Cross-channel mistake log (chat, speaking, drill, writing, test) | ✅ | `app/memory/store.py` |
| M2 | Error taxonomy (13 learnable patterns, German) | ✅ | `app/memory/taxonomy.py` |
| M3 | Rule detector (7 German A1–A2 patterns) incl. correct-use detection | ✅ | `app/memory/rules_de.py` |
| M4 | LLM detector (background, validated against the learner's words) | ✅ | `extractor.deep_analyse` |
| M5 | Error DNA: mastery, status, trend, channels, due-for-review | ✅ | `store.profile` |
| M6 | Memory injected into every tutor and speaking prompt | ✅ | `store.memory_brief_for_prompt` |
| M7 | Personal drills from the learner's own sentences + bank + LLM | ✅ | `app/memory/drills.py` |
| M8 | Spaced repetition (interval × 2.5 on success) | ✅ | `store.record_drill_success` |
| M9 | Class insights for teachers | ✅ | `store.class_overview` |
| M10 | Ingest homework/test text from the LMS | ✅ | `POST /v1/memory/{student}/analyse` |
| M11 | Teacher-editable taxonomy per course, more languages | ⏳ | |

## D. Speaking Room
| ID | Feature | Status | Code |
|---|---|---|---|
| S1 | Roleplay scenarios with goals (bakery A1, doctor A2, Ausbildung B1, free talk) | ✅ | `app/speaking/scenarios.py` |
| S2 | Voice in browser (speech recognition + synthesis, de-DE) | ✅ | `demo/app.js` |
| S3 | Natural corrections (recasts) + live goal tracking | ✅ | `app/speaking/engine.py` |
| S4 | Session report: goals, words, clarity, corrections, focus | ✅ | `engine.end_session` |
| S5 | Pronunciation practice (word-level match, indicative) | ✅ | `engine.pronunciation_check` |
| S6 | Server-side speech-to-text / text-to-speech + LiveKit realtime | ⏳ | docs/07 |
| S7 | Teacher-authored scenarios | ⏳ | |

## E. Platform
| ID | Feature | Status | Code |
|---|---|---|---|
| P1 | Provider gateway: OpenAI (ChatGPT) with offline fallback, reasoning-model support, background model | ✅ | `app/providers/llm.py` |
| P2 | Usage metering per tenant/user/feature | ✅ | `usage_events`, `/v1/admin/usage` |
| P3 | Tenant isolation on every query | ✅ | all repositories, tested |
| P4 | Service-key auth for backend → AI calls | ✅ | `app/security.py` |
| P5 | Safety: wellbeing escalation, prompt-injection notes, output cleaning | ✅ | `app/safety.py` |
| P6 | OpenAPI contract at `/docs` | ✅ | FastAPI |

## F. Added in v0.2
| ID | Feature | Status | Code |
|---|---|---|---|
| V1 | Voice orb: hands-free conversation, audio-reactive orb, 5 states | ✅ | `demo/voice.js` |
| V2 | On-device VAD + adaptive endpointing (0.8 s / 1.1 s for beginners) | ✅ | `voice.js → loop()` |
| V3 | Streaming spoken turns: instant `feedback` + per-sentence TTS | ✅ | `speaking/engine.learner_turn_stream` |
| V4 | Barge-in (interrupt by talking or tapping), server stream aborted | ✅ | `voice.js → interrupt()` |
| V5 | Teacher-like silence nudges with phrase suggestions | ✅ | `voice.js → nudge()` |
| V6 | Per-turn latency meter | ✅ | `voice.js → onLatency` |
| R1 | Real-time memory events (SSE) + live activity feed | ✅ | `memory/events.py`, `/v1/memory/{id}/stream` |
| R2 | Past conversations list + resume across devices | ✅ | `/v1/conversations`, `demo/app.js` |
| R3 | Episodic memory in prompts + "Welcome back" | ✅ | `store.recent_sessions`, `tutor/engine` |
| R4 | Learning journey (chat, speaking, tests) | ✅ | `/v1/memory/{id}/journey` |
| A1 | Practice tests: adaptive (from Error DNA), lesson, level check; 48-question bank | ✅ | `app/assessment/` |
| A2 | Test answers update Learner Memory with before/after mastery | ✅ | `assessment/engine.submit` |
| D1 | +4 rules, +4 taxonomy patterns (17 total, 49 drill items) | ✅ | `rules_de.py`, `taxonomy.py` |
| D2 | +8 lessons (Lektion 11–18) + Ausbildung & Life in Germany guide | ✅ | `sample_data/` |
| D3 | +4 scenarios (restaurant, train ticket, WG viewing, Bürgeramt) | ✅ | `speaking/scenarios.py` |
| D4 | 8 seeded students, 26 real sessions generated by the engines | ✅ | `app/seed.py` |
| P7 | In-memory retrieval index, versioned invalidation | ✅ | `knowledge/retriever.py` |
| P8 | Constant-query memory profile + cached prompt brief | ✅ | `memory/store.py` |
