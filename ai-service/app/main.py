"""LeapTutor AI - the AI layer of the LeapOS / AbroadLeap One platform.

Run:  uvicorn app.main:app --reload --port 8100
Docs: http://localhost:8100/docs   Demo: http://localhost:8100/demo"""
from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles

from . import __version__, db
from .api import admin, assessments, chat, consents, memory, speaking, tutors
from .config import BASE_DIR, settings
from .providers.embeddings import resolve_embeddings
from .providers.llm import resolve_llm
from .seed import seed

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")


@asynccontextmanager
async def lifespan(_: FastAPI):
    db.init_db()
    await resolve_llm()
    await resolve_embeddings()
    if settings.seed_demo_data:
        await seed()
    yield


app = FastAPI(
    title="LeapTutor AI",
    version=__version__,
    description=(
        "AI tutor service for LeapOS / AbroadLeap One: course-grounded tutor chat, **Learner Memory** "
        "(cross-channel error tracking + personal drills) and the voice **Speaking Room**.\n\n"
        "All endpoints expect identity headers from the main backend: `X-Tenant-Id`, `X-User-Id`, "
        "`X-User-Role` (+ `X-Service-Key` when configured). See docs/03-api-contract.md."
    ),
    lifespan=lifespan,
)
app.add_middleware(CORSMiddleware, allow_origins=settings.cors_origins, allow_methods=["*"], allow_headers=["*"])

for r in (admin.router, tutors.router, chat.router, memory.router, speaking.router, consents.router,
          assessments.router):
    app.include_router(r)

DEMO_DIR: Path = BASE_DIR / "demo"
app.mount("/demo", StaticFiles(directory=DEMO_DIR, html=True), name="demo")


@app.get("/", include_in_schema=False)
def root():
    return RedirectResponse("/demo/")
