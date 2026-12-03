"""Learner Memory endpoints - the signature feature."""
from __future__ import annotations

import asyncio
import json

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse

from ..memory import drills, events, extractor, store
from ..security import Identity, get_identity, require_self_or_staff, require_staff
from .schemas import AnalyseRequest, DrillAnswer, DrillRequest

router = APIRouter(prefix="/v1/memory", tags=["Learner Memory"])


@router.get("/class-overview", summary="Teacher view: patterns across students")
def class_overview(language: str = "de", student_ids: str | None = None, identity: Identity = Depends(get_identity)):
    require_staff(identity)
    ids = [s for s in (student_ids or "").split(",") if s]
    return store.class_overview(identity.tenant_id, ids or None, language)


@router.get("/{student_id}/profile", summary="The learner's Error DNA: skills, mastery, trends, focus")
def profile(student_id: str, language: str = "de", identity: Identity = Depends(get_identity)):
    require_self_or_staff(identity, student_id)
    return store.profile(identity.tenant_id, student_id, language)


@router.get(
    "/{student_id}/stream",
    summary="Real-time memory updates (Server-Sent Events)",
    description="Emits `event: memory` whenever this learner's memory changes (mistake, correct use, drill, test) "
                "from ANY channel or device, plus a heartbeat comment every 15 s. Clients refresh the views they show.",
)
async def stream(student_id: str, identity: Identity = Depends(get_identity)):
    require_self_or_staff(identity, student_id)
    tenant = identity.tenant_id
    q = events.subscribe(tenant, student_id)

    async def gen():
        try:
            yield "event: ready\ndata: {}\n\n"
            while True:
                try:
                    ev = await asyncio.wait_for(q.get(), timeout=15)
                    yield f"event: memory\ndata: {json.dumps(ev, ensure_ascii=False)}\n\n"
                except asyncio.TimeoutError:
                    yield ": heartbeat\n\n"
        finally:
            events.unsubscribe(tenant, student_id, q)

    return StreamingResponse(gen(), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


@router.get("/{student_id}/journey", summary="Learning journey: past chats, speaking sessions and tests")
def journey(student_id: str, limit: int = 20, identity: Identity = Depends(get_identity)):
    require_self_or_staff(identity, student_id)
    return store.journey(identity.tenant_id, student_id, min(limit, 100))


@router.get("/{student_id}/timeline", summary="Recent mistakes across chat, speaking, drills and writing")
def timeline(student_id: str, limit: int = 30, identity: Identity = Depends(get_identity)):
    require_self_or_staff(identity, student_id)
    return store.timeline(identity.tenant_id, student_id, min(limit, 200))


@router.post("/{student_id}/analyse", summary="Feed any learner text into memory (e.g. homework from the LMS)")
async def analyse(student_id: str, body: AnalyseRequest, identity: Identity = Depends(get_identity)):
    require_self_or_staff(identity, student_id)
    errors, correct, corrected = extractor.analyse_now(body.text, body.language)
    extra = await extractor.deep_analyse(
        text=body.text, language=body.language, level="A2", already=errors,
        usage_ctx={"tenant_id": identity.tenant_id, "user_id": student_id, "feature": "memory.analyse"},
    )
    all_errors = errors + extra
    extractor.save_findings(tenant_id=identity.tenant_id, student_id=student_id, language=body.language,
                            errors=all_errors, correct=correct, channel=body.channel, ref_id=body.ref_id)
    return {"errors": [e.as_dict() for e in all_errors], "correct": correct, "corrected": corrected}


@router.post("/{student_id}/drills", summary="Get personal drills for the learner's weakest / due skills")
async def make_drills(student_id: str, body: DrillRequest, identity: Identity = Depends(get_identity)):
    require_self_or_staff(identity, student_id)
    items = await drills.generate(identity.tenant_id, student_id, body.language, body.count)
    return {"drills": items}


@router.post("/{student_id}/drills/{drill_id}/answer", summary="Check a drill answer and update mastery")
def answer_drill(student_id: str, drill_id: str, body: DrillAnswer, identity: Identity = Depends(get_identity)):
    require_self_or_staff(identity, student_id)
    try:
        return drills.check(identity.tenant_id, student_id, drill_id, body.answer)
    except KeyError:
        raise HTTPException(404, "Drill not found")
