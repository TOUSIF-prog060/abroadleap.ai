"""Student <-> tutor conversation endpoints."""
from __future__ import annotations

import json

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse

from .. import db
from ..security import Identity, get_identity, require_staff
from ..tutor import engine
from .schemas import AskTeacherRequest, ChatRequest, FeedbackRequest, ResolveEscalation

router = APIRouter(prefix="/v1", tags=["Tutor chat"])


def _sse(event: dict) -> str:
    name = event.pop("event")
    return f"event: {name}\ndata: {json.dumps(event, ensure_ascii=False)}\n\n"


@router.post(
    "/tutors/{tutor_id}/chat",
    summary="Send a message, stream the reply (Server-Sent Events)",
    description="Events in order: `meta` (sources, detected mistakes), many `token` (text pieces), `done` "
                "(citations, message_id, memory update). On failure an `error` event is sent.",
)
async def chat_stream(tutor_id: str, body: ChatRequest, identity: Identity = Depends(get_identity)):
    # Validate synchronously so auth/permission errors return proper HTTP codes, not a broken stream.
    gen = engine.run_turn(identity, tutor_id, body.message, body.conversation_id, body.preview)
    first = await gen.__anext__()

    async def stream():
        yield _sse(first)
        try:
            async for ev in gen:
                yield _sse(ev)
        except Exception as exc:  # pragma: no cover - surfaced to the client
            yield _sse({"event": "error", "message": str(exc)})

    return StreamingResponse(stream(), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


@router.post("/tutors/{tutor_id}/chat/sync", summary="Send a message, get the full reply as JSON (no streaming)")
async def chat_sync(tutor_id: str, body: ChatRequest, identity: Identity = Depends(get_identity)):
    text, meta, done = [], {}, {}
    async for ev in engine.run_turn(identity, tutor_id, body.message, body.conversation_id, body.preview):
        if ev["event"] == "token":
            text.append(ev["text"])
        elif ev["event"] == "meta":
            meta = ev
        elif ev["event"] == "done":
            done = ev
    return {
        "conversation_id": done.get("conversation_id") or meta.get("conversation_id"),
        "message_id": done.get("message_id"),
        "reply": "".join(text).strip(),
        "citations": done.get("citations", []),
        "grounded": done.get("grounded", meta.get("grounded")),
        "handover_offered": done.get("handover_offered", False),
        "ai_generated": True,
        "sources": meta.get("sources", []),
        "detected_errors": meta.get("detected_errors", []),
        "memory": done.get("memory", {}),
        "provider": done.get("provider"),
        "latency_ms": done.get("latency_ms"),
    }


@router.get("/conversations", summary="List the current user's past conversations (newest first)")
def list_conversations(tutor_id: str | None = None, limit: int = 30, identity: Identity = Depends(get_identity)):
    sql = ("SELECT c.id, c.tutor_id, c.title, c.message_count, c.created_at, "
           "COALESCE(c.last_message_at, c.created_at) AS last_message_at, "
           "(SELECT COUNT(*) FROM learner_errors e JOIN messages m ON m.id=e.ref_id WHERE m.conversation_id=c.id) "
           "AS mistakes FROM conversations c WHERE c.tenant_id=? AND c.student_id=? AND c.message_count>0")
    params: list = [identity.tenant_id, identity.user_id]
    if tutor_id:
        sql += " AND c.tutor_id=?"
        params.append(tutor_id)
    return db.query(sql + " ORDER BY last_message_at DESC LIMIT ?", [*params, min(limit, 100)])


@router.get("/conversations/{conversation_id}/messages", summary="Conversation history")
def get_messages(conversation_id: str, identity: Identity = Depends(get_identity)):
    conv = db.query_one("SELECT * FROM conversations WHERE id=? AND tenant_id=?", (conversation_id, identity.tenant_id))
    if not conv or (conv["student_id"] != identity.user_id and not identity.is_staff):
        raise HTTPException(404, "Conversation not found")
    rows = db.query("SELECT id, role, content, citations, detected_errors, provider, feedback, created_at "
                    "FROM messages WHERE conversation_id=? ORDER BY created_at", (conversation_id,))
    for r in rows:
        r["citations"] = db.loads(r["citations"], [])
        r["detected_errors"] = db.loads(r["detected_errors"], [])
    return rows


@router.post("/messages/{message_id}/feedback", summary="Thumbs up/down on a tutor reply")
def feedback(message_id: str, body: FeedbackRequest, identity: Identity = Depends(get_identity)):
    row = db.query_one(
        "SELECT m.id FROM messages m JOIN conversations c ON c.id=m.conversation_id "
        "WHERE m.id=? AND m.tenant_id=? AND c.student_id=?", (message_id, identity.tenant_id, identity.user_id))
    if not row:
        raise HTTPException(404, "Message not found")
    db.execute("UPDATE messages SET feedback=? WHERE id=?", (body.value, message_id))
    return {"ok": True}


@router.post("/tutors/{tutor_id}/ask-teacher", summary="Escalate the question to a human teacher")
def ask_teacher(tutor_id: str, body: AskTeacherRequest, identity: Identity = Depends(get_identity)):
    esc_id = engine.ask_teacher(identity, tutor_id, body.conversation_id, body.question)
    return {"escalation_id": esc_id, "message": "Your teacher has been notified."}


@router.get("/escalations", summary="Teacher inbox of escalated questions")
def list_escalations(status: str = "open", identity: Identity = Depends(get_identity)):
    require_staff(identity)
    rows = db.query("SELECT * FROM tutor_escalations WHERE tenant_id=? AND status=? ORDER BY created_at DESC",
                    (identity.tenant_id, status))
    for r in rows:
        r["context"] = db.loads(r.get("context"), [])
    return rows


@router.post("/escalations/{escalation_id}/resolve", summary="Teacher answers an escalation")
def resolve_escalation(escalation_id: str, body: ResolveEscalation, identity: Identity = Depends(get_identity)):
    require_staff(identity)
    esc = db.query_one("SELECT * FROM tutor_escalations WHERE id=? AND tenant_id=?", (escalation_id, identity.tenant_id))
    if not esc:
        raise HTTPException(404, "Escalation not found")
    with db.tx() as conn:
        conn.execute("UPDATE tutor_escalations SET status='resolved', teacher_reply=?, resolved_at=? WHERE id=?",
                     (body.reply, db.now(), escalation_id))
        if esc["conversation_id"]:  # voice hand-overs have no chat to post into; the reply stays on the ticket
            conn.execute(
                "INSERT INTO messages (id,tenant_id,conversation_id,role,content,provider,created_at) "
                "VALUES (?,?,?,?,?,?,?)",
                (db.new_id("msg"), identity.tenant_id, esc["conversation_id"], "assistant",
                 f"Your teacher replied: {body.reply}", "teacher", db.now()),
            )
    return {"ok": True}
