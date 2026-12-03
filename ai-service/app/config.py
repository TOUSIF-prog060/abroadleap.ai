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
    # --- LLM ---------------------------------------------------------------
    # auto | ollama | openai_compatible | offline
    llm_provider: str = _env("LLM_PROVIDER", "auto")
    ollama_url: str = _env("OLLAMA_URL", "http://localhost:11434")
    ollama_model: str = _env("OLLAMA_MODEL", "qwen2.5:7b")
    openai_base_url: str = _env("OPENAI_BASE_URL", "https://api.openai.com/v1")
    openai_api_key: str = _env("OPENAI_API_KEY", "")
    openai_model: str = _env("OPENAI_MODEL", "gpt-4o-mini")
    llm_timeout_s: float = float(_env("LLM_TIMEOUT_S", "120"))

    # --- Embeddings --------------------------------------------------------
    # auto | ollama | openai_compatible | offline
    embed_provider: str = _env("EMBED_PROVIDER", "auto")
    ollama_embed_model: str = _env("OLLAMA_EMBED_MODEL", "bge-m3")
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
    student_daily_message_limit: int = int(_env("STUDENT_DAILY_MESSAGE_LIMIT", "200"))

    seed_demo_data: bool = _env("SEED_DEMO_DATA", "true").lower() == "true"


settings = Settings()
