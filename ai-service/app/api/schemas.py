"""Request/response bodies. FastAPI turns these into the OpenAPI spec at /docs and /openapi.json,
which is the integration contract for the backend and frontend teams."""
from __future__ import annotations

from typing import Annotated, Literal

from pydantic import BaseModel, Field

# one recognition hypothesis (speech-to-text alternative)
Alternative = Annotated[str, Field(max_length=1000)]


class TutorCreate(BaseModel):
    name: str = Field(..., examples=["Frau Schmidt - German A2"])
    course_id: str | None = Field(None, description="Course id in the main LMS (optional)")
    persona: str = ""
    target_language: str = "de"
    explain_language: str = "en"
    level: str = Field("A1", examples=["A1", "A2", "B1"])
    tone: str = "friendly, patient, encouraging"
    teacher_instructions: str = ""
    allowed_modes: list[str] = ["qa", "grammar", "vocab", "practice"]
    allow_general_knowledge: bool = True


class TutorUpdate(BaseModel):
    name: str | None = None
    course_id: str | None = None
    persona: str | None = None
    level: str | None = None
    tone: str | None = None
    explain_language: str | None = None
    teacher_instructions: str | None = None
    allowed_modes: list[str] | None = None
    allow_general_knowledge: bool | None = None


class ChatRequest(BaseModel):
    message: str = Field(..., max_length=4000, examples=["Gestern ich habe nach Berlin gefahren."])
    conversation_id: str | None = None
    preview: bool = Field(False, description="Teacher test chat: not saved to learner memory")


class FeedbackRequest(BaseModel):
    value: Literal[-1, 1]


class AskTeacherRequest(BaseModel):
    conversation_id: str
    question: str | None = None


class ResolveEscalation(BaseModel):
    reply: str


class AnalyseRequest(BaseModel):
    text: str = Field(..., max_length=6000, description="Any learner text, e.g. a homework submission from the LMS")
    language: str = "de"
    channel: Literal["chat", "speaking", "drill", "writing", "test"] = "writing"
    ref_id: str | None = Field(None, description="Id of the item in the main platform (submission id etc.)")


class DrillRequest(BaseModel):
    count: int = Field(5, ge=1, le=10)
    language: str = "de"


class DrillAnswer(BaseModel):
    answer: str


class SpeakingStart(BaseModel):
    scenario_id: str = Field(..., examples=["baeckerei"])
    tutor_id: str | None = Field(None, description="Teacher mode: whose course books (knowledge sources) to teach from",
                                 examples=["tut_demo_german"])
    duration_min: int | None = Field(None, ge=1, le=30, description="Session length; once it has passed the next "
                                     "turn closes the scene and the session ends with its report")
    difficulty: Literal["A1", "A2", "B1"] | None = Field(None, description="Default: the scenario's level")
    topic: str | None = Field(None, max_length=80, description="free_talk only: what to talk about",
                              examples=["my weekend"])


class SpeakingTurn(BaseModel):
    text: str = Field(..., max_length=1000, description="Transcript from speech recognition")
    confidence: float | None = Field(None, ge=0, le=1, description="Recognition confidence 0-1 if available")
    interrupted: bool = Field(False, description="True if the learner talked over the AI (barge-in)")
    speech_ms: int | None = Field(None, ge=0, le=120000, description="How long the learner spoke (client voice detector)")
    wait_ms: int | None = Field(None, ge=0, le=120000,
                                description="Time from the AI finishing to the learner starting to speak")
    alternatives: list[Alternative] = Field(default_factory=list, max_length=6,
                                    description="Other recognition hypotheses (best first); the pronunciation "
                                                "check keeps the one closest to the target phrase")


class ConsentGrant(BaseModel):
    type: Literal["voice_processing"] = "voice_processing"
    version: str = Field(..., min_length=1, max_length=40, description="Version of the consent text that was shown",
                         examples=["voice-2026-12"])
    granted_by: Literal["self", "guardian"] = "self"


class PronunciationCheck(BaseModel):
    target: str = Field(..., max_length=300)
    heard: str = Field(..., max_length=300)
    confidence: float | None = Field(None, ge=0, le=1)
    alternatives: list[Alternative] = Field(default_factory=list, max_length=6,
                                    description="Other recognition hypotheses (best first); the pronunciation "
                                                "check keeps the one closest to the target phrase")
