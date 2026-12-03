"""Tutor management + knowledge library (teacher side)."""
from __future__ import annotations

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile

from .. import db
from ..knowledge import ingest, retriever
from ..knowledge.parsing import UnsupportedFile
from ..security import Identity, get_identity, require_staff
from .schemas import TutorCreate, TutorUpdate

router = APIRouter(prefix="/v1/tutors", tags=["Tutors & knowledge"])

MAX_UPLOAD_BYTES = 15 * 1024 * 1024


def _public(t: dict) -> dict:
    t = dict(t)
    t["allowed_modes"] = db.loads(t["allowed_modes"], [])
    t["allow_general_knowledge"] = bool(t["allow_general_knowledge"])
    stats = db.query_one(
        "SELECT COUNT(*) AS sources, COALESCE(SUM(chunk_count),0) AS chunks FROM knowledge_sources "
        "WHERE tutor_id=? AND tenant_id=? AND status='ready'", (t["id"], t["tenant_id"]))
    t.update(stats)
    return t


def _get(identity: Identity, tutor_id: str) -> dict:
    t = db.query_one("SELECT * FROM tutors WHERE id=? AND tenant_id=?", (tutor_id, identity.tenant_id))
    if not t:
        raise HTTPException(404, "Tutor not found")
    if t["status"] != "published" and not identity.is_staff:
        raise HTTPException(403, "This tutor is not published yet")
    return t


@router.post("", status_code=201, summary="Create a tutor (teacher/admin)")
def create_tutor(body: TutorCreate, identity: Identity = Depends(get_identity)):
    require_staff(identity)
    tutor_id = db.new_id("tut")
    ts = db.now()
    db.execute(
        "INSERT INTO tutors (id,tenant_id,course_id,name,persona,target_language,explain_language,level,tone,"
        "teacher_instructions,allowed_modes,allow_general_knowledge,status,created_by,created_at,updated_at) "
        "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
        (tutor_id, identity.tenant_id, body.course_id, body.name, body.persona, body.target_language,
         body.explain_language, body.level, body.tone, body.teacher_instructions, db.dumps(body.allowed_modes),
         int(body.allow_general_knowledge), "draft", identity.user_id, ts, ts),
    )
    return _public(db.query_one("SELECT * FROM tutors WHERE id=?", (tutor_id,)))


@router.get("", summary="List tutors (students see published ones only)")
def list_tutors(identity: Identity = Depends(get_identity)):
    sql = "SELECT * FROM tutors WHERE tenant_id=?"
    if not identity.is_staff:
        sql += " AND status='published'"
    return [_public(t) for t in db.query(sql + " ORDER BY created_at", (identity.tenant_id,))]


@router.get("/{tutor_id}", summary="Get one tutor")
def get_tutor(tutor_id: str, identity: Identity = Depends(get_identity)):
    return _public(_get(identity, tutor_id))


@router.patch("/{tutor_id}", summary="Update tutor settings (teacher/admin)")
def update_tutor(tutor_id: str, body: TutorUpdate, identity: Identity = Depends(get_identity)):
    require_staff(identity)
    _get(identity, tutor_id)
    changes = body.model_dump(exclude_none=True)
    if "allowed_modes" in changes:
        changes["allowed_modes"] = db.dumps(changes["allowed_modes"])
    if "allow_general_knowledge" in changes:
        changes["allow_general_knowledge"] = int(changes["allow_general_knowledge"])
    if changes:
        cols = ", ".join(f"{k}=?" for k in changes)
        db.execute(f"UPDATE tutors SET {cols}, updated_at=? WHERE id=? AND tenant_id=?",
                   (*changes.values(), db.now(), tutor_id, identity.tenant_id))
    return _public(_get(identity, tutor_id))


@router.post("/{tutor_id}/publish", summary="Publish the tutor so students can use it")
def publish_tutor(tutor_id: str, identity: Identity = Depends(get_identity)):
    require_staff(identity)
    _get(identity, tutor_id)
    db.execute("UPDATE tutors SET status='published', updated_at=? WHERE id=? AND tenant_id=?",
               (db.now(), tutor_id, identity.tenant_id))
    return _public(_get(identity, tutor_id))


@router.post("/{tutor_id}/sources", status_code=201, summary="Upload course material (.md .txt .pdf .docx)")
async def upload_source(
    tutor_id: str, file: UploadFile = File(...), title: str | None = Form(None),
    identity: Identity = Depends(get_identity),
):
    require_staff(identity)
    _get(identity, tutor_id)
    data = await file.read()
    if len(data) > MAX_UPLOAD_BYTES:
        raise HTTPException(413, "File too large (max 15 MB in the prototype)")
    try:
        return await ingest.ingest_bytes(
            tenant_id=identity.tenant_id, tutor_id=tutor_id, filename=file.filename or "upload.txt", data=data,
            title=title, mime_type=file.content_type, created_by=identity.user_id,
        )
    except ingest.DuplicateSource as exc:
        raise HTTPException(409, str(exc))
    except UnsupportedFile as exc:
        raise HTTPException(422, str(exc))


@router.get("/{tutor_id}/sources", summary="List the tutor's knowledge sources")
def list_sources(tutor_id: str, identity: Identity = Depends(get_identity)):
    require_staff(identity)
    _get(identity, tutor_id)
    return db.query("SELECT id,title,filename,status,error,chunk_count,created_at FROM knowledge_sources "
                    "WHERE tutor_id=? AND tenant_id=? ORDER BY created_at", (tutor_id, identity.tenant_id))


@router.delete("/{tutor_id}/sources/{source_id}", summary="Remove a source (and its chunks) from the tutor")
def delete_source(tutor_id: str, source_id: str, identity: Identity = Depends(get_identity)):
    require_staff(identity)
    _get(identity, tutor_id)
    src = db.query_one("SELECT id FROM knowledge_sources WHERE id=? AND tutor_id=? AND tenant_id=?",
                       (source_id, tutor_id, identity.tenant_id))
    if not src:
        raise HTTPException(404, "Source not found")
    with db.tx() as conn:
        conn.execute("DELETE FROM knowledge_chunks WHERE source_id=? AND tenant_id=?", (source_id, identity.tenant_id))
        conn.execute("UPDATE knowledge_sources SET status='unpublished', chunk_count=0 WHERE id=?", (source_id,))
    retriever.bump_version(identity.tenant_id, tutor_id)
    return {"ok": True}


@router.get("/{tutor_id}/search", summary="Retrieval preview: what would the tutor read for this question?")
async def search(tutor_id: str, q: str, identity: Identity = Depends(get_identity)):
    require_staff(identity)
    _get(identity, tutor_id)
    hits = await retriever.search(identity.tenant_id, tutor_id, q)
    return {"query": q, "grounded": retriever.is_grounded(hits), "hits": [h.as_public() for h in hits]}
