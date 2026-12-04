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
3. **Speaking Room with a voice orb**: hands-free conversation like ChatGPT voice. The orb reacts to your voice, the
   reply starts after about a second (sentence streaming), you can interrupt, and the partner waits patiently like a
   teacher. Eight real-life roleplays (bakery, doctor, Ausbildung interview, restaurant, train, WG, Bürgeramt, free talk).
4. **Real-time and episodic memory**: every screen updates live; the tutor greets you with what you did last time;
   past conversations resume on any device.
5. **Practice tests** (48 questions, 12 lessons) including an **adaptive test built from your Error DNA**; every answer
   updates the memory.
6. **Powered by ChatGPT (OpenAI API)**: tutor replies, roleplay characters, deeper mistake analysis and drills use
   OpenAI models (`gpt-4.1-mini` by default); search uses OpenAI embeddings. Without a key the service still runs in a
   deterministic offline mode (rules + templates), so a demo never breaks.

## Quick start (Windows)

```bat
cd ai-service
start.bat
```
Put your key in `ai-service/.env` (`OPENAI_API_KEY=sk-...`, copied from `.env.example`), then open
http://localhost:8100/demo. The badge shows **ChatGPT · gpt-4.1-mini**. Full steps: [docs/08-setup-and-run.md](docs/08-setup-and-run.md).

## Team responsibilities

| Team | Owns | Talks to the AI service via |
|---|---|---|
| Frontend (web + 2 mobile apps) | UI screens, microphone/speaker, rendering streams | Backend proxy (recommended) or direct with signed headers |
| Backend (LMS/CRM) | Users, auth, courses, enrolments, tenants | Server-to-server REST with `X-Service-Key` + identity headers |
| **AI (this repo)** | Tutor, retrieval, Learner Memory, speaking engine, AI safety, usage metering | n/a |

Integration details: [docs/12-integration-guide.md](docs/12-integration-guide.md) and [docs/03-api-contract.md](docs/03-api-contract.md).
Scale and latency: [docs/13-performance-and-scale.md](docs/13-performance-and-scale.md). Docker: `docker compose up --build`.
