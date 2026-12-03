"""Practice tests endpoints."""
from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from ..assessment import engine
from ..security import Identity, get_identity

router = APIRouter(prefix="/v1/assessments", tags=["Practice tests"])


class StartTest(BaseModel):
    kind: Literal["adaptive", "lesson", "level"] = "adaptive"
    lesson: str | None = Field(None, examples=["L5"])
    level: str | None = Field(None, examples=["A2"])


class SubmitTest(BaseModel):
    answers: dict[str, str] = Field(..., description="question_id -> answer (option text for mcq)")


@router.get("", summary="Available tests for the current learner (adaptive, level checks, lessons)")
def catalogue(identity: Identity = Depends(get_identity)):
    return engine.catalogue(identity)


@router.post("/start", status_code=201, summary="Start a test: returns questions without answers")
def start(body: StartTest, identity: Identity = Depends(get_identity)):
    return engine.start(identity, body.kind, body.lesson, body.level)


@router.post("/attempts/{attempt_id}/submit", summary="Submit answers: graded instantly, updates Learner Memory")
def submit(attempt_id: str, body: SubmitTest, identity: Identity = Depends(get_identity)):
    return engine.submit(identity, attempt_id, body.answers)


@router.get("/history", summary="The learner's past test attempts")
def history(identity: Identity = Depends(get_identity)):
    return engine.history(identity)
