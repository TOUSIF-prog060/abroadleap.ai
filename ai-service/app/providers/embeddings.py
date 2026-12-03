"""Embedding providers.

* ollama            - e.g. `bge-m3` (multilingual, strong for German + English). Free, local.
* openai_compatible - any OpenAI-style /embeddings endpoint.
* offline           - hashed character n-gram vectors. No model download, no key, decent for
                      keyword-ish matching; combined with BM25 in the retriever it works well
                      enough for a demo on course notes.

Chunks store the `embed_model` they were created with; the retriever only compares vectors
from the same model, and /v1/admin/reindex rebuilds them after a provider switch."""
from __future__ import annotations

import hashlib
import logging
import math
import re
import unicodedata

import httpx
import numpy as np

from ..config import settings

log = logging.getLogger("leaptutor.embed")

OFFLINE_DIM = 1024


def normalise_text(text: str) -> str:
    text = unicodedata.normalize("NFKC", text).lower()
    text = text.replace("ß", "ss").replace("ä", "ae").replace("ö", "oe").replace("ü", "ue")
    return re.sub(r"\s+", " ", text).strip()


def _bucket(token: str) -> tuple[int, float]:
    h = hashlib.blake2b(token.encode("utf-8"), digest_size=8).digest()
    value = int.from_bytes(h, "little")
    return value % OFFLINE_DIM, (1.0 if (value >> 63) & 1 else -1.0)


class EmbeddingProvider:
    name = "base"
    model = ""

    @property
    def model_id(self) -> str:
        return f"{self.name}:{self.model}"

    async def embed(self, texts: list[str]) -> np.ndarray:  # pragma: no cover
        raise NotImplementedError

    async def health(self) -> bool:
        return True


class OfflineEmbeddings(EmbeddingProvider):
    name = "offline"
    model = f"hash-ngram-{OFFLINE_DIM}"

    def _vector(self, text: str) -> np.ndarray:
        vec = np.zeros(OFFLINE_DIM, dtype=np.float32)
        norm = normalise_text(text)
        words = re.findall(r"[a-z0-9]+", norm)
        feats: dict[str, float] = {}
        for w in words:
            feats[f"w:{w}"] = feats.get(f"w:{w}", 0) + 1.0
            padded = f" {w} "
            for n in (3, 4, 5):
                for i in range(max(1, len(padded) - n + 1)):
                    g = f"c{n}:{padded[i:i + n]}"
                    feats[g] = feats.get(g, 0) + 0.5
        for feat, count in feats.items():
            idx, sign = _bucket(feat)
            vec[idx] += sign * (1.0 + math.log(count))
        n = np.linalg.norm(vec)
        return vec / n if n > 0 else vec

    async def embed(self, texts: list[str]) -> np.ndarray:
        return np.vstack([self._vector(t) for t in texts]) if texts else np.zeros((0, OFFLINE_DIM), np.float32)


class OllamaEmbeddings(EmbeddingProvider):
    name = "ollama"

    def __init__(self, url: str, model: str):
        self.url = url.rstrip("/")
        self.model = model

    async def health(self) -> bool:
        try:
            await self.embed(["ping"])
            return True
        except Exception:
            return False

    async def embed(self, texts: list[str]) -> np.ndarray:
        out: list[list[float]] = []
        async with httpx.AsyncClient(timeout=120) as client:
            for i in range(0, len(texts), 32):
                r = await client.post(f"{self.url}/api/embed", json={"model": self.model, "input": texts[i:i + 32]})
                r.raise_for_status()
                out.extend(r.json()["embeddings"])
        arr = np.asarray(out, dtype=np.float32)
        norms = np.linalg.norm(arr, axis=1, keepdims=True)
        return arr / np.where(norms == 0, 1, norms)


class OpenAICompatibleEmbeddings(EmbeddingProvider):
    name = "openai_compatible"

    def __init__(self, base_url: str, api_key: str, model: str):
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.model = model

    async def health(self) -> bool:
        try:
            await self.embed(["ping"])
            return True
        except Exception:
            return False

    async def embed(self, texts: list[str]) -> np.ndarray:
        out: list[list[float]] = []
        headers = {"Authorization": f"Bearer {self.api_key}"} if self.api_key else {}
        async with httpx.AsyncClient(timeout=120) as client:
            for i in range(0, len(texts), 96):
                r = await client.post(
                    f"{self.base_url}/embeddings", headers=headers,
                    json={"model": self.model, "input": texts[i:i + 96]},
                )
                r.raise_for_status()
                out.extend(d["embedding"] for d in sorted(r.json()["data"], key=lambda d: d["index"]))
        arr = np.asarray(out, dtype=np.float32)
        norms = np.linalg.norm(arr, axis=1, keepdims=True)
        return arr / np.where(norms == 0, 1, norms)


_active: EmbeddingProvider = OfflineEmbeddings()


async def resolve_embeddings() -> EmbeddingProvider:
    global _active
    choice = settings.embed_provider.lower()
    candidates: list[EmbeddingProvider] = []
    if choice in ("auto", "ollama"):
        candidates.append(OllamaEmbeddings(settings.ollama_url, settings.ollama_embed_model))
    if choice in ("auto", "openai_compatible") and (settings.openai_api_key or choice == "openai_compatible"):
        candidates.append(
            OpenAICompatibleEmbeddings(settings.openai_base_url, settings.openai_api_key, settings.openai_embed_model)
        )
    for provider in candidates:
        if await provider.health():
            _active = provider
            log.info("Embedding provider: %s", provider.model_id)
            return _active
    _active = OfflineEmbeddings()
    log.info("Embedding provider: %s", _active.model_id)
    return _active


def get_embedder() -> EmbeddingProvider:
    return _active


def to_blob(vec: np.ndarray) -> bytes:
    return np.asarray(vec, dtype=np.float32).tobytes()


def from_blob(blob: bytes) -> np.ndarray:
    return np.frombuffer(blob, dtype=np.float32)
