"""Speaking Room endpoints (voice roleplay). The client does speech-to-text / text-to-speech."""
from __future__ import annotations

import json

from fastapi import APIRouter, Depends, Query
from fastapi.responses import StreamingResponse

from ..security import Identity, get_identity
from ..speaking import engine
from ..speaking.scenarios import SCENARIOS
from .schemas import PronunciationCheck, SpeakingStart, SpeakingTurn

router = APIRouter(prefix="/v1/speaking", tags=["Speaking Room"])


@router.get("/scenarios", summary="Available roleplay scenarios")
def scenarios(identity: Identity = Depends(get_identity)):
    return [s.public() for s in SCENARIOS.values()]


@router.post("/sessions", status_code=201, summary="Start a speaking session (returns the AI's opening line)")
def start(body: SpeakingStart, identity: Identity = Depends(get_identity)):
    return engine.start_session(identity, body.scenario_id, body.tutor_id, body.duration_min, body.difficulty,
                                body.topic)


@router.get("/sessions", summary="Practice history: my speaking sessions, newest first (paginated)")
def history(limit: int = Query(20, ge=1, le=100), cursor: str | None = Query(None, max_length=80),
            identity: Identity = Depends(get_identity)):
    return engine.list_sessions(identity, limit, cursor)


@router.get("/sessions/{session_id}", summary="One session: transcript + report (own sessions; staff: same tenant)")
def session_detail(session_id: str, identity: Identity = Depends(get_identity)):
    return engine.get_session(identity, session_id)


@router.post("/sessions/{session_id}/turns", summary="Send the learner's transcribed turn, get the AI reply")
async def turn(session_id: str, body: SpeakingTurn, identity: Identity = Depends(get_identity)):
    return await engine.learner_turn(identity, session_id, body.text, body.confidence, body.alternatives,
                                    {"speech_ms": body.speech_ms, "wait_ms": body.wait_ms})


@router.post(
    "/sessions/{session_id}/turns/stream",
    summary="Low-latency spoken turn (SSE): instant feedback, then each sentence as soon as it is ready",
    description="Events: `feedback` (corrections + goals, ~ms), `sentence` (speak it immediately; queue the next), "
                "`done` (full text + latency). Start text-to-speech on the first `sentence` event.",
)
async def turn_stream(session_id: str, body: SpeakingTurn, identity: Identity = Depends(get_identity)):
    gen = engine.learner_turn_stream(identity, session_id, body.text, body.confidence, body.interrupted,
                                     body.alternatives, {"speech_ms": body.speech_ms, "wait_ms": body.wait_ms})
    first = await gen.__anext__()  # raise 404/409 as real HTTP errors before streaming starts

    async def stream():
        for ev in [first]:
            yield f"event: {ev.pop('event')}\ndata: {json.dumps(ev, ensure_ascii=False)}\n\n"
        try:
            async for ev in gen:
                yield f"event: {ev.pop('event')}\ndata: {json.dumps(ev, ensure_ascii=False)}\n\n"
        except Exception as exc:  # pragma: no cover
            yield f"event: error\ndata: {json.dumps({'message': str(exc)})}\n\n"

    return StreamingResponse(stream(), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


@router.post("/sessions/{session_id}/end", summary="End the session and get the feedback report")
def end(session_id: str, identity: Identity = Depends(get_identity)):
    return engine.end_session(identity, session_id)


@router.post("/pronunciation-check", summary="Compare a target sentence with what speech recognition heard")
def pronunciation(body: PronunciationCheck, identity: Identity = Depends(get_identity)):
    return engine.pronunciation_check(body.target, body.heard, body.confidence, body.alternatives)
