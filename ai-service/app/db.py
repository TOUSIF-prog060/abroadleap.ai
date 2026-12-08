"""SQLite storage for the prototype.

Every table carries tenant_id and every query in the repositories filters on it.
The schema mirrors the production design (PostgreSQL + pgvector, see docs/04-data-model.md),
so moving to Postgres is a driver swap plus a vector column, not a redesign."""
from __future__ import annotations

import json
import sqlite3
import threading
import time
import uuid
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterator

from .config import settings

SCHEMA = """
CREATE TABLE IF NOT EXISTS tutors (
  id TEXT PRIMARY KEY,
  tenant_id TEXT NOT NULL,
  course_id TEXT,
  name TEXT NOT NULL,
  persona TEXT NOT NULL DEFAULT '',
  target_language TEXT NOT NULL DEFAULT 'de',
  explain_language TEXT NOT NULL DEFAULT 'en',
  level TEXT NOT NULL DEFAULT 'A1',
  tone TEXT NOT NULL DEFAULT 'friendly, patient, encouraging',
  teacher_instructions TEXT NOT NULL DEFAULT '',
  allowed_modes TEXT NOT NULL DEFAULT '["qa","grammar","vocab","practice"]',
  allow_general_knowledge INTEGER NOT NULL DEFAULT 1,
  status TEXT NOT NULL DEFAULT 'draft',
  kb_version INTEGER NOT NULL DEFAULT 0,   -- bumped on every knowledge change (cache invalidation)
  created_by TEXT,
  created_at REAL NOT NULL,
  updated_at REAL NOT NULL
);
CREATE INDEX IF NOT EXISTS ix_tutors_tenant ON tutors(tenant_id);

CREATE TABLE IF NOT EXISTS knowledge_sources (
  id TEXT PRIMARY KEY,
  tenant_id TEXT NOT NULL,
  tutor_id TEXT NOT NULL,
  title TEXT NOT NULL,
  filename TEXT,
  mime_type TEXT,
  checksum TEXT NOT NULL,
  status TEXT NOT NULL DEFAULT 'processing',
  error TEXT,
  chunk_count INTEGER NOT NULL DEFAULT 0,
  created_by TEXT,
  created_at REAL NOT NULL
);
CREATE INDEX IF NOT EXISTS ix_sources_tutor ON knowledge_sources(tenant_id, tutor_id);

CREATE TABLE IF NOT EXISTS knowledge_chunks (
  id TEXT PRIMARY KEY,
  tenant_id TEXT NOT NULL,
  tutor_id TEXT NOT NULL,
  source_id TEXT NOT NULL,
  idx INTEGER NOT NULL,
  heading_path TEXT,
  page INTEGER,
  content TEXT NOT NULL,
  token_count INTEGER NOT NULL,
  embedding BLOB NOT NULL,
  embed_model TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS ix_chunks_tutor ON knowledge_chunks(tenant_id, tutor_id);

CREATE TABLE IF NOT EXISTS conversations (
  id TEXT PRIMARY KEY,
  tenant_id TEXT NOT NULL,
  tutor_id TEXT NOT NULL,
  student_id TEXT NOT NULL,
  is_preview INTEGER NOT NULL DEFAULT 0,
  title TEXT,
  last_message_at REAL,
  message_count INTEGER NOT NULL DEFAULT 0,
  created_at REAL NOT NULL
);
CREATE INDEX IF NOT EXISTS ix_conv_student ON conversations(tenant_id, student_id);

CREATE TABLE IF NOT EXISTS messages (
  id TEXT PRIMARY KEY,
  tenant_id TEXT NOT NULL,
  conversation_id TEXT NOT NULL,
  role TEXT NOT NULL,
  content TEXT NOT NULL,
  citations TEXT,
  retrieval TEXT,
  detected_errors TEXT,
  provider TEXT,
  latency_ms INTEGER,
  feedback INTEGER,
  created_at REAL NOT NULL
);
CREATE INDEX IF NOT EXISTS ix_msg_conv ON messages(conversation_id, created_at);

-- Learner Memory: every individual mistake (the evidence)
CREATE TABLE IF NOT EXISTS learner_errors (
  id TEXT PRIMARY KEY,
  tenant_id TEXT NOT NULL,
  student_id TEXT NOT NULL,
  language TEXT NOT NULL,
  category TEXT NOT NULL,
  original TEXT NOT NULL,
  corrected TEXT NOT NULL,
  span TEXT,                      -- the exact wrong words
  fix TEXT,                       -- the replacement
  explanation TEXT,
  channel TEXT NOT NULL,          -- chat | speaking | drill
  ref_id TEXT,                    -- message / speaking turn / drill id
  detector TEXT NOT NULL,         -- rules | llm
  created_at REAL NOT NULL
);
CREATE INDEX IF NOT EXISTS ix_err_student ON learner_errors(tenant_id, student_id, language, created_at);
CREATE INDEX IF NOT EXISTS ix_err_ref ON learner_errors(ref_id);

-- Learner Memory: per-skill state (the "Error DNA")
CREATE TABLE IF NOT EXISTS skill_memory (
  tenant_id TEXT NOT NULL,
  student_id TEXT NOT NULL,
  language TEXT NOT NULL,
  category TEXT NOT NULL,
  error_count INTEGER NOT NULL DEFAULT 0,
  correct_count INTEGER NOT NULL DEFAULT 0,
  mastery REAL NOT NULL DEFAULT 0.5,
  interval_days REAL NOT NULL DEFAULT 1,
  next_review_at REAL NOT NULL,
  last_error_at REAL,
  last_correct_at REAL,
  PRIMARY KEY (tenant_id, student_id, language, category)
);

CREATE TABLE IF NOT EXISTS drills (
  id TEXT PRIMARY KEY,
  tenant_id TEXT NOT NULL,
  student_id TEXT NOT NULL,
  language TEXT NOT NULL,
  category TEXT NOT NULL,
  kind TEXT NOT NULL,             -- fix_your_sentence | fill_gap | choose
  prompt TEXT NOT NULL,
  accept TEXT NOT NULL,           -- JSON list of accepted answers
  hint TEXT,
  explanation TEXT,
  origin_error_id TEXT,
  status TEXT NOT NULL DEFAULT 'open',
  user_answer TEXT,
  correct INTEGER,
  created_at REAL NOT NULL,
  answered_at REAL
);
CREATE INDEX IF NOT EXISTS ix_drills_student ON drills(tenant_id, student_id, status);

CREATE TABLE IF NOT EXISTS speaking_sessions (
  id TEXT PRIMARY KEY,
  tenant_id TEXT NOT NULL,
  student_id TEXT NOT NULL,
  scenario_id TEXT NOT NULL,
  status TEXT NOT NULL DEFAULT 'live',
  goals_state TEXT NOT NULL DEFAULT '{}',
  state TEXT NOT NULL DEFAULT '{}',
  step INTEGER NOT NULL DEFAULT 0,
  report TEXT,
  started_at REAL NOT NULL,
  ended_at REAL,
  metered_at REAL,                -- server clock: voice time is billed up to here
  voice_seconds REAL NOT NULL DEFAULT 0,
  speech_ms_total INTEGER NOT NULL DEFAULT 0   -- client-reported speaking time, only a cross-check
);

CREATE INDEX IF NOT EXISTS ix_speak_student ON speaking_sessions(tenant_id, student_id, started_at);

CREATE TABLE IF NOT EXISTS speaking_turns (
  id TEXT PRIMARY KEY,
  tenant_id TEXT NOT NULL,
  session_id TEXT NOT NULL,
  speaker TEXT NOT NULL,          -- learner | ai
  text TEXT NOT NULL,
  confidence REAL,
  meta TEXT NOT NULL DEFAULT '{}',
  created_at REAL NOT NULL
);
CREATE INDEX IF NOT EXISTS ix_turns_session ON speaking_turns(session_id, created_at);

-- Handover to a human (AI-FR-08). Chat rows have tutor + conversation; voice rows have the speaking session.
CREATE TABLE IF NOT EXISTS tutor_escalations (
  id TEXT PRIMARY KEY,
  tenant_id TEXT NOT NULL,
  tutor_id TEXT,
  conversation_id TEXT,
  speaking_session_id TEXT,
  channel TEXT NOT NULL DEFAULT 'chat',   -- chat | voice
  message_id TEXT,                -- chat message or speaking turn id
  student_id TEXT NOT NULL,
  reason TEXT NOT NULL,           -- student_request | no_source | safety | stuck
  question TEXT,
  context TEXT,                   -- JSON: last turns before the handover
  status TEXT NOT NULL DEFAULT 'open',
  teacher_reply TEXT,
  created_at REAL NOT NULL,
  resolved_at REAL
);
CREATE INDEX IF NOT EXISTS ix_esc_tutor ON tutor_escalations(tenant_id, tutor_id, status);

-- Consent records (client: "Voice Tutor: consent"; minors need a guardian's consent). Revoking keeps the row.
CREATE TABLE IF NOT EXISTS consent_records (
  id TEXT PRIMARY KEY,
  tenant_id TEXT NOT NULL,
  user_id TEXT NOT NULL,
  type TEXT NOT NULL,             -- voice_processing
  version TEXT NOT NULL,          -- version of the consent text the person agreed to
  granted_by TEXT NOT NULL,       -- self | guardian
  granted_at REAL NOT NULL,
  revoked_at REAL
);
CREATE INDEX IF NOT EXISTS ix_consent_user ON consent_records(tenant_id, user_id, type);

-- Per-tenant settings owned by this service (until the platform's settings service provides them)
CREATE TABLE IF NOT EXISTS tenant_settings (
  tenant_id TEXT PRIMARY KEY,
  voice_requires_guardian_consent INTEGER NOT NULL DEFAULT 0,
  updated_at REAL
);

-- Domain event outbox (client events, e.g. ai.safety.escalated). A relay publishes new rows to the platform queue.
CREATE TABLE IF NOT EXISTS ai_events (
  id TEXT PRIMARY KEY,
  tenant_id TEXT NOT NULL,
  type TEXT NOT NULL,
  payload TEXT NOT NULL DEFAULT '{}',
  created_at REAL NOT NULL,
  published_at REAL
);
CREATE INDEX IF NOT EXISTS ix_events_tenant ON ai_events(tenant_id, type, created_at);

CREATE TABLE IF NOT EXISTS assessment_attempts (
  id TEXT PRIMARY KEY,
  tenant_id TEXT NOT NULL,
  student_id TEXT NOT NULL,
  kind TEXT NOT NULL,             -- adaptive | lesson | level
  title TEXT NOT NULL,
  question_ids TEXT NOT NULL,     -- JSON list
  answers TEXT,                   -- JSON {question_id: answer}
  score INTEGER,
  max_score INTEGER,
  result TEXT,                    -- JSON per-question + per-category breakdown
  started_at REAL NOT NULL,
  submitted_at REAL
);
CREATE INDEX IF NOT EXISTS ix_attempts_student ON assessment_attempts(tenant_id, student_id, started_at);

CREATE TABLE IF NOT EXISTS usage_events (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  tenant_id TEXT NOT NULL,
  user_id TEXT,
  feature TEXT NOT NULL,
  provider TEXT,
  model TEXT,
  input_tokens INTEGER,
  output_tokens INTEGER,
  latency_ms INTEGER,
  status TEXT,
  voice_seconds REAL,             -- voice minutes metering (server clock), NULL for model calls
  created_at REAL NOT NULL
);
CREATE INDEX IF NOT EXISTS ix_usage_tenant ON usage_events(tenant_id, created_at);
CREATE INDEX IF NOT EXISTS ix_usage_user ON usage_events(tenant_id, user_id, created_at);

-- Soft / hard usage limit reached (AI-AC-05: notify the admin). One row per scope, metric, level and period.
CREATE TABLE IF NOT EXISTS admin_notifications (
  id TEXT PRIMARY KEY,
  tenant_id TEXT NOT NULL,
  user_id TEXT NOT NULL DEFAULT '',   -- '' = the whole tenant
  kind TEXT NOT NULL,                 -- usage.threshold_reached
  metric TEXT NOT NULL,               -- daily_turns | voice_minutes_day | voice_minutes_month
  level TEXT NOT NULL,                -- soft | hard
  period TEXT NOT NULL,               -- 2026-12-08 (daily) | 2026-12 (monthly), Asia/Kolkata
  used REAL,
  limit_value REAL,
  message TEXT,
  created_at REAL NOT NULL,
  UNIQUE (tenant_id, user_id, metric, level, period)
);
"""

_lock = threading.RLock()
_conn: sqlite3.Connection | None = None


def _connect() -> sqlite3.Connection:
    global _conn
    if _conn is None:
        Path(settings.db_path).parent.mkdir(parents=True, exist_ok=True)
        _conn = sqlite3.connect(settings.db_path, check_same_thread=False, isolation_level=None)
        _conn.row_factory = sqlite3.Row
        _conn.execute("PRAGMA journal_mode=WAL")
        _conn.execute("PRAGMA foreign_keys=ON")
        _conn.executescript(SCHEMA)
        _migrate(_conn)
    return _conn


# Columns added after v0.1.0. SQLite's CREATE TABLE IF NOT EXISTS never alters an existing table,
# so older local databases get the new columns here (production uses proper migrations, e.g. Alembic).
_ADDED_COLUMNS = {
    "tutors": [("kb_version", "INTEGER NOT NULL DEFAULT 0")],
    "learner_errors": [("span", "TEXT"), ("fix", "TEXT")],
    "conversations": [("title", "TEXT"), ("last_message_at", "REAL"), ("message_count", "INTEGER NOT NULL DEFAULT 0")],
    # v0.4: teacher mode keeps the phrase being practised, attempts, tutor (book library) and phrases learned
    "speaking_sessions": [("state", "TEXT NOT NULL DEFAULT '{}'"),
                          # v0.7: voice-minute metering
                          ("metered_at", "REAL"), ("voice_seconds", "REAL NOT NULL DEFAULT 0"),
                          ("speech_ms_total", "INTEGER NOT NULL DEFAULT 0")],
    "usage_events": [("voice_seconds", "REAL")],
    # v0.6: real per-turn measurements for the speaking report (timing, German share, goals, pronunciation)
    "speaking_turns": [("meta", "TEXT NOT NULL DEFAULT '{}'")],
    # v0.7: voice escalations (no tutor / conversation), with the turns before the handover as context
    "tutor_escalations": [("speaking_session_id", "TEXT"), ("channel", "TEXT NOT NULL DEFAULT 'chat'"),
                          ("context", "TEXT")],
}


def _migrate(conn: sqlite3.Connection) -> None:
    for table, cols in _ADDED_COLUMNS.items():
        existing = {r[1] for r in conn.execute(f"PRAGMA table_info({table})").fetchall()}
        for name, ddl in cols:
            if name not in existing:
                conn.execute(f"ALTER TABLE {table} ADD COLUMN {name} {ddl}")
    _relax_not_null(conn, "tutor_escalations", ("tutor_id", "conversation_id"))


def _relax_not_null(conn: sqlite3.Connection, table: str, columns: tuple[str, ...]) -> None:
    """v0.7: voice escalations have no tutor / conversation. SQLite can't drop NOT NULL in place, so an older
    table is rebuilt from the current SCHEMA definition and its rows are copied over."""
    info = conn.execute(f"PRAGMA table_info({table})").fetchall()
    if not any(r[1] in columns and r[3] for r in info):
        return
    old_cols = [r[1] for r in info]
    start = SCHEMA.index(f"CREATE TABLE IF NOT EXISTS {table} (")
    ddl = SCHEMA[start:SCHEMA.index(");", start) + 2]
    conn.execute(f"ALTER TABLE {table} RENAME TO {table}_v06")
    conn.execute(f"DROP INDEX IF EXISTS ix_esc_tutor")
    conn.execute(ddl)
    new_cols = {r[1] for r in conn.execute(f"PRAGMA table_info({table})").fetchall()}
    keep = ", ".join(c for c in old_cols if c in new_cols)
    conn.execute(f"INSERT INTO {table} ({keep}) SELECT {keep} FROM {table}_v06")
    conn.execute(f"DROP TABLE {table}_v06")
    conn.execute("CREATE INDEX IF NOT EXISTS ix_esc_tutor ON tutor_escalations(tenant_id, tutor_id, status)")


def init_db() -> None:
    _connect()


def reset_connection() -> None:
    """Used by tests to point at a fresh database."""
    global _conn
    with _lock:
        if _conn is not None:
            _conn.close()
        _conn = None


@contextmanager
def tx() -> Iterator[sqlite3.Connection]:
    conn = _connect()
    with _lock:
        conn.execute("BEGIN")
        try:
            yield conn
            conn.execute("COMMIT")
        except Exception:
            conn.execute("ROLLBACK")
            raise


def query(sql: str, params: tuple | list = ()) -> list[dict[str, Any]]:
    conn = _connect()
    with _lock:
        return [dict(r) for r in conn.execute(sql, params).fetchall()]


def query_one(sql: str, params: tuple | list = ()) -> dict[str, Any] | None:
    rows = query(sql, params)
    return rows[0] if rows else None


def execute(sql: str, params: tuple | list = ()) -> None:
    conn = _connect()
    with _lock:
        conn.execute(sql, params)


def new_id(prefix: str) -> str:
    return f"{prefix}_{uuid.uuid4().hex[:16]}"


def now() -> float:
    return time.time()


def dumps(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False)


def loads(value: str | None, default: Any = None) -> Any:
    if value in (None, ""):
        return default
    return json.loads(value)
