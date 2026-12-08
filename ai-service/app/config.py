"""Central configuration. Every setting can be overridden with an environment variable
(or a .env file in ai-service/). Defaults run fully offline with no API keys."""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent  # ai-service/


def _load_dotenv() -> None:
    env_file = BASE_DIR / ".env"
    if not env_file.exists():
        return
    for line in env_file.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


_load_dotenv()


def _env(name: str, default: str) -> str:
    return os.environ.get(name, default)


@dataclass(frozen=True)
class Settings:
    # --- LLM: OpenAI (ChatGPT models) ----------------------------------------
    # openai = use the OpenAI API (needs OPENAI_API_KEY); offline = rules + templates, no AI model.
    # If the key is missing or the API is unreachable, the service falls back to offline so it never breaks.
    llm_provider: str = _env("LLM_PROVIDER", "openai")
    openai_api_key: str = _env("OPENAI_API_KEY", "")
    openai_base_url: str = _env("OPENAI_BASE_URL", "https://api.openai.com/v1")
    # Fast, non-reasoning model = quick first word for voice. Reasoning models (gpt-5*, o*) also work.
    openai_model: str = _env("OPENAI_MODEL", "gpt-4.1-mini")
    # Optional cheaper/faster model for background jobs (error analysis, drills). Empty = same as OPENAI_MODEL.
    openai_model_background: str = _env("OPENAI_MODEL_BACKGROUND", "")
    reasoning_effort: str = _env("OPENAI_REASONING_EFFORT", "low")  # only sent to reasoning models
    llm_timeout_s: float = float(_env("LLM_TIMEOUT_S", "60"))

    # --- Embeddings (meaning-based search over course material) -------------
    # openai | offline
    embed_provider: str = _env("EMBED_PROVIDER", "openai")
    openai_embed_model: str = _env("OPENAI_EMBED_MODEL", "text-embedding-3-small")

    # --- Storage -----------------------------------------------------------
    db_path: str = _env("DB_PATH", str(BASE_DIR / "data" / "leaptutor.db"))

    # --- Integration / security -------------------------------------------
    # Shared secret the main backend sends as X-Service-Key. Empty = dev mode (no check).
    service_key: str = _env("SERVICE_KEY", "")
    cors_origins: list[str] = field(
        default_factory=lambda: [o.strip() for o in _env("CORS_ORIGINS", "*").split(",")]
    )

    # --- Tutor behaviour -----------------------------------------------------
    retrieval_top_k: int = int(_env("RETRIEVAL_TOP_K", "6"))
    # Cosine threshold for "the course material answers this". Empty = provider default
    # (offline hash vectors: 0.26, neural embeddings: 0.45). Calibrate on your golden set.
    min_relevance: str = _env("MIN_RELEVANCE", "")
    min_bm25: float = float(_env("MIN_BM25", "1.5"))
    history_turns: int = int(_env("HISTORY_TURNS", "8"))
    # --- Usage limits (AI-FR-06, AI-AC-05) ---------------------------------
    # One per-student daily counter shared by chat messages and voice turns (rolling 24 h; staff are exempt).
    student_daily_message_limit: int = int(_env("STUDENT_DAILY_MESSAGE_LIMIT", "200"))
    # Voice minutes, metered from the server clock: per student per rolling 24 h, per tenant per calendar month (IST).
    student_daily_voice_minutes: float = float(_env("STUDENT_DAILY_VOICE_MINUTES", "30"))
    tenant_monthly_voice_minutes: float = float(_env("TENANT_MONTHLY_VOICE_MINUTES", "3000"))
    # Soft limit: warn the learner and notify the admin at this % of any limit. Hard limit (100%) blocks new usage.
    usage_soft_limit_pct: int = int(_env("USAGE_SOFT_LIMIT_PCT", "80"))

    seed_demo_data: bool = _env("SEED_DEMO_DATA", "true").lower() == "true"

    # Client rule AI-FR-07 / AI-AC-04: AI-generated questions must not reach students before a human approves them.
    # Until the teacher review queue (Test Generator, TST-FR-13) exists, AI-written drills stay OFF; students get drills
    # built from their own sentences + the curated (teacher-approved) bank only.
    ai_generated_drills: bool = _env("AI_GENERATED_DRILLS", "false").lower() == "true"


settings = Settings()
