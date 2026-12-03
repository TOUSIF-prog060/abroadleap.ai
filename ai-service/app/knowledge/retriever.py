"""Hybrid retrieval: dense vectors + BM25 keywords, fused with Reciprocal Rank Fusion.

Performance: each tutor's knowledge is loaded ONCE into an in-memory index
  * embeddings as one contiguous float32 matrix -> similarity for all chunks is one matrix-vector product
  * BM25 as an inverted index (term -> postings) -> scoring touches only the query's terms
The index is keyed by (tenant, tutor, kb_version, embed_model). `tutors.kb_version` is bumped on every
upload/removal/reindex, so every worker process notices changes with one primary-key lookup per query.

Permission rule: only chunks of `ready` sources attached to this tutor, inside this tenant.
(In production the same filter runs inside PostgreSQL with RLS + pgvector.)"""
from __future__ import annotations

import math
import re
import threading
from collections import Counter
from dataclasses import dataclass, field

import numpy as np

from .. import db
from ..config import settings
from ..providers.embeddings import from_blob, get_embedder, normalise_text

STOPWORDS = set(
    """der die das und ist ich du er sie es wir ihr ein eine einen dem den des zu mit von im in am an auf
    nicht was wie wo the a an and is are to of in on for it what how do does i you my me can with this that""".split()
)
K1, B = 1.4, 0.75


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


@dataclass
class TutorIndex:
    key: tuple
    rows: list[dict]
    matrix: np.ndarray                      # (n, d) float32, rows L2-normalised; zero rows = other model
    postings: dict[str, tuple[np.ndarray, np.ndarray]] = field(default_factory=dict)  # term -> (doc idx, tf)
    doc_len: np.ndarray = field(default_factory=lambda: np.zeros(0))
    avgdl: float = 1.0

    @property
    def size(self) -> int:
        return len(self.rows)


_lock = threading.Lock()
_indexes: dict[tuple[str, str], TutorIndex] = {}


def _kb_version(tenant_id: str, tutor_id: str) -> int:
    row = db.query_one("SELECT kb_version FROM tutors WHERE id=? AND tenant_id=?", (tutor_id, tenant_id))
    return row["kb_version"] if row else -1


def bump_version(tenant_id: str, tutor_id: str) -> None:
    """Call after any change to a tutor's knowledge (ingest, delete, reindex)."""
    db.execute("UPDATE tutors SET kb_version = kb_version + 1 WHERE id=? AND tenant_id=?", (tutor_id, tenant_id))
    with _lock:
        _indexes.pop((tenant_id, tutor_id), None)


def _build(tenant_id: str, tutor_id: str, key: tuple, model_id: str) -> TutorIndex:
    rows = db.query(
        """SELECT c.id, c.source_id, s.title AS source_title, c.heading_path, c.page, c.content,
                  c.embedding, c.embed_model
           FROM knowledge_chunks c
           JOIN knowledge_sources s ON s.id = c.source_id AND s.tenant_id = c.tenant_id
           WHERE c.tenant_id = ? AND c.tutor_id = ? AND s.status = 'ready' ORDER BY c.source_id, c.idx""",
        (tenant_id, tutor_id),
    )
    vecs = [from_blob(r.pop("embedding")) for r in rows]
    dim = max((v.shape[0] for v, r in zip(vecs, rows) if r["embed_model"] == model_id), default=0)
    matrix = np.zeros((len(rows), dim), dtype=np.float32)
    for i, (v, r) in enumerate(zip(vecs, rows)):
        if r["embed_model"] == model_id and v.shape[0] == dim:
            matrix[i] = v
    # inverted index for BM25
    term_docs: dict[str, list[tuple[int, int]]] = {}
    lengths = np.zeros(len(rows), dtype=np.float32)
    for i, r in enumerate(rows):
        toks = _tokens(f"{r['heading_path']} {r['content']}")
        lengths[i] = len(toks) or 1
        for term, tf in Counter(toks).items():
            term_docs.setdefault(term, []).append((i, tf))
    postings = {t: (np.array([d for d, _ in v], dtype=np.int32), np.array([tf for _, tf in v], dtype=np.float32))
                for t, v in term_docs.items()}
    return TutorIndex(key, rows, matrix, postings, lengths, float(lengths.mean()) if len(rows) else 1.0)


def get_index(tenant_id: str, tutor_id: str) -> TutorIndex:
    model_id = get_embedder().model_id
    key = (tenant_id, tutor_id, _kb_version(tenant_id, tutor_id), model_id)
    with _lock:
        idx = _indexes.get((tenant_id, tutor_id))
        if idx and idx.key == key:
            return idx
    idx = _build(tenant_id, tutor_id, key, model_id)
    with _lock:
        _indexes[(tenant_id, tutor_id)] = idx
    return idx


def _bm25(idx: TutorIndex, query: str) -> np.ndarray:
    scores = np.zeros(idx.size, dtype=np.float32)
    n = idx.size
    for term in set(_tokens(query)):
        post = idx.postings.get(term)
        if post is None:
            continue
        docs, tf = post
        idf = math.log(1 + (n - len(docs) + 0.5) / (len(docs) + 0.5))
        dl = idx.doc_len[docs]
        scores[docs] += idf * tf * (K1 + 1) / (tf + K1 * (1 - B + B * dl / idx.avgdl))
    return scores


async def search(tenant_id: str, tutor_id: str, query: str, top_k: int | None = None) -> list[Hit]:
    top_k = top_k or settings.retrieval_top_k
    if not query.strip():
        return []
    idx = get_index(tenant_id, tutor_id)
    if idx.size == 0:
        return []
    if idx.matrix.shape[1]:
        qvec = (await get_embedder().embed([query]))[0].astype(np.float32)
        cos = idx.matrix @ qvec if qvec.shape[0] == idx.matrix.shape[1] else np.full(idx.size, -1.0)
        cos = np.where(np.any(idx.matrix != 0, axis=1), cos, -1.0)
    else:
        cos = np.full(idx.size, -1.0)
    bm = _bm25(idx, query)

    rrf = np.zeros(idx.size)
    for ranking in (np.argsort(-cos), np.argsort(-bm)):
        for rank, i in enumerate(ranking[:40]):
            rrf[i] += 1.0 / (60 + rank + 1)
    hits = []
    for i in np.argsort(-rrf)[:top_k]:
        if cos[i] < 0 and bm[i] <= 0:
            continue
        r = idx.rows[i]
        hits.append(Hit(r["id"], r["source_id"], r["source_title"], r["heading_path"], r["page"], r["content"],
                        float(cos[i]), float(bm[i]), float(rrf[i])))
    for n, h in enumerate(hits, start=1):
        h.ref = f"S{n}"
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
