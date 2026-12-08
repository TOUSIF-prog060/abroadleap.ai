# 04 · Data model

Defined in `ai-service/app/db.py` (SQLite for the prototype). Every table has `tenant_id`.
The AI service stores **only AI data**; users, courses and enrolments stay in the main backend and are referenced by id.

| Table | Purpose | Key columns |
|---|---|---|
| `tutors` | Tutor configuration | tenant_id, course_id, level, persona, teacher_instructions, allow_general_knowledge, status, kb_version |
| `knowledge_sources` | Uploaded files | tutor_id, checksum, status (processing/ready/failed/unpublished), chunk_count |
| `knowledge_chunks` | Searchable pieces | source_id, heading_path, page, content, embedding (float32 blob), embed_model |
| `conversations` | Chat threads | tutor_id, student_id, is_preview, title, last_message_at, message_count |
| `messages` | Chat messages | role, content, citations, retrieval, detected_errors, provider, latency_ms, feedback |
| `learner_errors` | **Memory evidence**: every mistake | category, original, corrected, span, fix, explanation, channel, ref_id, detector |
| `skill_memory` | **Error DNA** per student × pattern | error_count, correct_count, mastery, interval_days, next_review_at |
| `drills` | Personal practice items | category, kind (fix_your_sentence/bank/llm), prompt, accept, origin_error_id, correct |
| `speaking_sessions` | Voice roleplays | scenario_id, status (active/ended/paused_safety), goals_state, state (incl. `settings`: duration_min, difficulty, topic), report, metered_at, voice_seconds, speech_ms_total |
| `speaking_turns` | Transcript | speaker, text, confidence |
| `tutor_escalations` | Ask-my-teacher and safety hand-overs | channel (chat/voice), tutor_id?, conversation_id?, speaking_session_id?, reason, question, context (last turns, JSON), status, teacher_reply |
| `assessment_attempts` | Practice tests | kind, title, question_ids, answers, score, result (JSON incl. mastery before/after) |
| `usage_events` | Metering | user_id, feature, provider, model, tokens, latency_ms, status, voice_seconds (voice turns: provider `voice`, model `server-clock`) |
| `admin_notifications` | Limits reached (v0.7) | user_id ('' = tenant), kind, metric, level (soft/hard), period, used, limit_value, message; UNIQUE(tenant_id, user_id, metric, level, period) |
| `consent_records` | Consent (v0.7) | user_id, type (voice_processing), version, granted_by (self/guardian), granted_at, revoked_at |
| `tenant_settings` | Per-tenant settings owned by this service (v0.7) | voice_requires_guardian_consent |
| `ai_events` | Event outbox (v0.7) | type (`ai.safety.escalated`, `ai.usage.threshold_reached`), payload, created_at, published_at |

## Migration to PostgreSQL (production)

| Prototype | Production |
|---|---|
| `sqlite3` + `db.py` helpers | PostgreSQL 16 via SQLAlchemy/asyncpg (same SQL, `?` → `$1`) |
| `embedding BLOB` + NumPy cosine | `embedding vector(1024)` + HNSW index (pgvector), `ORDER BY embedding <=> $q` |
| BM25 in Python | `tsvector` generated column + GIN index, `ts_rank_cd` |
| `tenant_id` filter in every query | Same filter **plus** Row-Level Security policies (`current_setting('app.tenant_id')`) |
| REAL unix timestamps | `timestamptz` |
| In-process background task | Queue (Redis + arq/Celery) for ingestion and deep analysis |

Retention (to agree with the client): raw chat and speaking transcripts 12 months, `learner_errors` for the duration
of enrolment, `usage_events` 24 months. Export and delete per student via the backend's data-request flow.

**Reference data (code, versioned with the service):** error taxonomy + drill banks (`memory/taxonomy.py`, 17 patterns,
49 items), question bank (`assessment/bank.py`, 48 questions, 12 lessons), scenarios (`speaking/scenarios.py`, 8),
course material (`sample_data/`, 18 lessons + guide). In production these become teacher-editable tables
(`taxonomy_categories`, `questions`, `scenarios`) per tenant/course.

**Migrations:** `db._migrate` adds columns introduced after v0.1 to existing local databases. v0.7 also rebuilds
`tutor_escalations` once to make `tutor_id` and `conversation_id` nullable (`_relax_not_null`). Production uses Alembic.

Retention for v0.7 tables (to agree with the client): `consent_records` for as long as the account exists plus the
legal proof period, never deleted on withdrawal (only `revoked_at` is set); `ai_events` until published plus 30 days.
