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
| `speaking_sessions` | Voice roleplays | scenario_id, goals_state, report |
| `speaking_turns` | Transcript | speaker, text, confidence |
| `tutor_escalations` | Ask-my-teacher | reason, question, status, teacher_reply |
| `assessment_attempts` | Practice tests | kind, title, question_ids, answers, score, result (JSON incl. mastery before/after) |
| `usage_events` | Metering | feature, provider, model, tokens, latency_ms, status |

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

**Migrations:** `db._migrate` adds columns introduced after v0.1 to existing local databases. Production uses Alembic.
