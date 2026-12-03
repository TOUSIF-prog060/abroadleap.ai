# Changelog

## [0.1.0] - 2026-12-04 · Prototype
### Added
- AI service (FastAPI) with tenant-scoped SQLite storage and OpenAPI contract at `/docs`.
- Provider gateway: Ollama, OpenAI-compatible, offline fallback; usage metering.
- Knowledge: upload .md/.txt/.pdf/.docx, structure-aware chunking, hybrid retrieval (vectors + BM25 + RRF), grounding check, citations.
- Tutor chat: streaming SSE + sync endpoint, Socratic prompt, teacher instructions, preview mode, feedback, ask-my-teacher escalations.
- **Learner Memory**: error taxonomy, German rule detector (7 patterns + correct-use detection), background LLM detector,
  Error DNA (mastery, trend, channels, review schedule), personal drills from the learner's own sentences, class insights,
  LMS analyse hook.
- Speaking Room: 4 scenarios with goals, recasts, session report, pronunciation check; browser voice in the demo.
- Demo UI: student chat, speaking room, learner memory, tutor studio, class insights.
- Seed data (tenant `germanleap`), 35 automated tests, documentation set and ADR-001 to ADR-004.
