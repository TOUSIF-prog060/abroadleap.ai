"""Speaking Room endpoints (voice roleplay). The client does speech-to-text / text-to-speech."""
from __future__ import annotations

from fastapi import APIRouter, Depends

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
    return engine.start_session(identity, body.scenario_id)


@router.post("/sessions/{session_id}/turns", summary="Send the learner's transcribed turn, get the AI reply")
async def turn(session_id: str, body: SpeakingTurn, identity: Identity = Depends(get_identity)):
    return await engine.learner_turn(identity, session_id, body.text, body.confidence)


@router.post("/sessions/{session_id}/end", summary="End the session and get the feedback report")
def end(session_id: str, identity: Identity = Depends(get_identity)):
    return engine.end_session(identity, session_id)


@router.post("/pronunciation-check", summary="Compare a target sentence with what speech recognition heard")
def pronunciation(body: PronunciationCheck, identity: Identity = Depends(get_identity)):
    return engine.pronunciation_check(body.target, body.heard, body.confidence)
