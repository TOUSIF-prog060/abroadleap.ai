# LeapTutor AI

**The AI layer of AbroadLeap One / LeapOS**: an AI language tutor that remembers how each student learns.

This repository holds the **AI service** owned by the AI team. The web app and the two mobile apps (frontend team) and the
main LMS/CRM backend (backend team) integrate with it through a documented REST + streaming API.

| What | Where |
|---|---|
| AI service (Python / FastAPI) | [`ai-service/`](ai-service/) |
| Client demo UI (served by the service) | `ai-service/demo/` → http://localhost:8100/demo |
| Live API reference (OpenAPI) | http://localhost:8100/docs |
| Project documentation | [`docs/`](docs/README.md) |
| Architecture decisions | [`docs/adr/`](docs/adr/) |
| Change log | [`CHANGELOG.md`](CHANGELOG.md) |

## What makes it different

1. **Learner Memory** *(signature feature)*: one memory of every mistake a student makes, across tutor chat, voice
   conversations, drills and homework. It builds an **Error DNA** (mastery per grammar pattern), and the tutor uses it in
   every reply ("this is the same *sein* rule as last time"). Students practise with drills built from **their own sentences**.
2. **Course-grounded tutor**: answers come from the teacher's own material, with citations. It says so when the material
   doesn't cover a question and can hand the question to the teacher.
3. **Speaking Room**: voice roleplays of real situations (bakery, doctor's appointment, Ausbildung interview), with live goals,
   natural corrections, a feedback report and pronunciation practice.
4. **Free and local by default**: runs with **no API key**. It uses a local model through Ollama, falls back to a
   deterministic offline mode, and uses the browser's built-in speech. Paid providers are a config switch.

## Quick start (Windows)

```bat
cd ai-service
start.bat
```
Then open http://localhost:8100/demo. For the live AI model, install [Ollama](https://ollama.com) and run
`ollama pull qwen2.5:7b` and `ollama pull bge-m3`. Full steps: [docs/08-setup-and-run.md](docs/08-setup-and-run.md).

## Team responsibilities

| Team | Owns | Talks to the AI service via |
|---|---|---|
| Frontend (web + 2 mobile apps) | UI screens, microphone/speaker, rendering streams | Backend proxy (recommended) or direct with signed headers |
| Backend (LMS/CRM) | Users, auth, courses, enrolments, tenants | Server-to-server REST with `X-Service-Key` + identity headers |
| **AI (this repo)** | Tutor, retrieval, Learner Memory, speaking engine, AI safety, usage metering | n/a |

Integration details: [docs/03-api-contract.md](docs/03-api-contract.md).
