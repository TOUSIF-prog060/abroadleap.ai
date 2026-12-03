"""Ingestion: file -> sections -> chunks -> embeddings -> knowledge_chunks rows."""
from __future__ import annotations

import hashlib
import logging

from .. import db
from ..providers.embeddings import get_embedder, to_blob
from .chunker import chunk_sections
from .parsing import UnsupportedFile, parse_file

log = logging.getLogger("leaptutor.ingest")


class DuplicateSource(ValueError):
    pass


async def ingest_bytes(
    *, tenant_id: str, tutor_id: str, filename: str, data: bytes, title: str | None = None,
    mime_type: str | None = None, created_by: str | None = None,
) -> dict:
    checksum = hashlib.sha256(data).hexdigest()
    existing = db.query_one(
        "SELECT id FROM knowledge_sources WHERE tenant_id=? AND tutor_id=? AND checksum=? AND status='ready'",
        (tenant_id, tutor_id, checksum),
    )
    if existing:
        raise DuplicateSource(f"This file is already in the tutor's library ({existing['id']}).")

    source_id = db.new_id("src")
    title = title or filename.rsplit(".", 1)[0]
    db.execute(
        "INSERT INTO knowledge_sources (id,tenant_id,tutor_id,title,filename,mime_type,checksum,status,created_by,"
        "created_at) VALUES (?,?,?,?,?,?,?,?,?,?)",
        (source_id, tenant_id, tutor_id, title, filename, mime_type, checksum, "processing", created_by, db.now()),
    )
    try:
        sections = parse_file(filename, data, title)
        chunks = chunk_sections(sections)
        if not chunks:
            raise UnsupportedFile("No text found in this file.")
        embedder = get_embedder()
        vectors = await embedder.embed([c.embed_text for c in chunks])
        with db.tx() as conn:
            for i, (chunk, vec) in enumerate(zip(chunks, vectors)):
                conn.execute(
                    "INSERT INTO knowledge_chunks (id,tenant_id,tutor_id,source_id,idx,heading_path,page,content,"
                    "token_count,embedding,embed_model) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                    (db.new_id("chk"), tenant_id, tutor_id, source_id, i, chunk.heading_path, chunk.page,
                     chunk.content, chunk.token_count, to_blob(vec), embedder.model_id),
                )
            conn.execute(
                "UPDATE knowledge_sources SET status='ready', chunk_count=? WHERE id=?", (len(chunks), source_id)
            )
    except Exception as exc:
        log.exception("Ingestion failed for %s", filename)
        db.execute("UPDATE knowledge_sources SET status='failed', error=? WHERE id=?", (str(exc), source_id))
        raise
    from .retriever import bump_version
    bump_version(tenant_id, tutor_id)
    return db.query_one("SELECT * FROM knowledge_sources WHERE id=?", (source_id,))


async def reindex_tutor(tenant_id: str, tutor_id: str) -> int:
    """Re-embed every chunk with the current embedding provider (after switching providers)."""
    rows = db.query(
        "SELECT id, heading_path, content FROM knowledge_chunks WHERE tenant_id=? AND tutor_id=?",
        (tenant_id, tutor_id),
    )
    if not rows:
        return 0
    embedder = get_embedder()
    vectors = await embedder.embed([f"{r['heading_path']}\n\n{r['content']}" for r in rows])
    with db.tx() as conn:
        for row, vec in zip(rows, vectors):
            conn.execute(
                "UPDATE knowledge_chunks SET embedding=?, embed_model=? WHERE id=?",
                (to_blob(vec), embedder.model_id, row["id"]),
            )
    from .retriever import bump_version
    bump_version(tenant_id, tutor_id)
    return len(rows)
