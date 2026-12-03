"""Hybrid retrieval: dense vectors + BM25 keywords, fused with Reciprocal Rank Fusion.

Permission rule: only chunks of `ready` sources attached to this tutor, inside this tenant.
(In production the same filter runs inside PostgreSQL with RLS + pgvector.)"""
from __future__ import annotations

import math
import re
from collections import Counter
from dataclasses import dataclass

import numpy as np

from .. import db
from ..config import settings
from ..providers.embeddings import from_blob, get_embedder, normalise_text

STOPWORDS = set(
    """der die das und ist ich du er sie es wir ihr ein eine einen dem den des zu mit von im in am an auf
    nicht was wie wo the a an and is are to of in on for it what how do does i you my me can with this that""".split()
)


@dataclass
class Hit:
    chunk_id: str
    source_id: str
    source_title: str
    heading_path: str
    page: int | None
    content: str
    cosine: float
    bm25: float
    score: float
    ref: str = ""  # S1, S2 ... assigned for the prompt

    def as_public(self) -> dict:
        return {
            "ref": self.ref, "chunk_id": self.chunk_id, "source_id": self.source_id,
            "source_title": self.source_title, "section": self.heading_path, "page": self.page,
            "score": round(self.score, 4), "cosine": round(self.cosine, 4), "bm25": round(self.bm25, 3),
            "preview": self.content[:220],
        }


def _tokens(text: str) -> list[str]:
    return [t for t in re.findall(r"[a-z0-9]+", normalise_text(text)) if t not in STOPWORDS and len(t) > 1]


def _bm25(query: str, docs: list[str], k1: float = 1.4, b: float = 0.75) -> np.ndarray:
    q = _tokens(query)
    tokenised = [_tokens(d) for d in docs]
    n = len(docs)
    if not q or n == 0:
        return np.zeros(n)
    avgdl = sum(len(t) for t in tokenised) / n or 1
    df = Counter(term for toks in tokenised for term in set(toks))
    scores = np.zeros(n)
    for i, toks in enumerate(tokenised):
        tf = Counter(toks)
        dl = len(toks) or 1
        for term in q:
            if term not in tf:
                continue
            idf = math.log(1 + (n - df[term] + 0.5) / (df[term] + 0.5))
            scores[i] += idf * tf[term] * (k1 + 1) / (tf[term] + k1 * (1 - b + b * dl / avgdl))
    return scores


async def search(tenant_id: str, tutor_id: str, query: str, top_k: int | None = None) -> list[Hit]:
    top_k = top_k or settings.retrieval_top_k
    rows = db.query(
        """SELECT c.id, c.source_id, s.title AS source_title, c.heading_path, c.page, c.content,
                  c.embedding, c.embed_model
           FROM knowledge_chunks c
           JOIN knowledge_sources s ON s.id = c.source_id AND s.tenant_id = c.tenant_id
           WHERE c.tenant_id = ? AND c.tutor_id = ? AND s.status = 'ready'""",
        (tenant_id, tutor_id),
    )
    if not rows or not query.strip():
        return []

    embedder = get_embedder()
    qvec = (await embedder.embed([query]))[0]
    cos = np.full(len(rows), -1.0)
    for i, r in enumerate(rows):
        if r["embed_model"] == embedder.model_id:
            v = from_blob(r["embedding"])
            if v.shape == qvec.shape:
                cos[i] = float(np.dot(v, qvec))
    bm = _bm25(query, [f"{r['heading_path']} {r['content']}" for r in rows])

    # Reciprocal Rank Fusion
    rrf = np.zeros(len(rows))
    for ranking in (np.argsort(-cos), np.argsort(-bm)):
        for rank, idx in enumerate(ranking[:40]):
            rrf[idx] += 1.0 / (60 + rank + 1)
    order = np.argsort(-rrf)[:top_k]

    hits = []
    for idx in order:
        r = rows[idx]
        if cos[idx] < 0 and bm[idx] <= 0:
            continue
        hits.append(Hit(r["id"], r["source_id"], r["source_title"], r["heading_path"], r["page"], r["content"],
                        float(cos[idx]), float(bm[idx]), float(rrf[idx])))
    for i, h in enumerate(hits, start=1):
        h.ref = f"S{i}"
    return hits


def is_grounded(hits: list[Hit]) -> bool:
    """Do we have course material that actually answers this? Calibrate MIN_RELEVANCE on the golden set."""
    if not hits:
        return False
    if settings.min_relevance:
        threshold = float(settings.min_relevance)
    else:
        threshold = 0.26 if get_embedder().name == "offline" else 0.45
    best = max(hits, key=lambda h: h.cosine)
    return best.cosine >= threshold or max(h.bm25 for h in hits) >= settings.min_bm25
