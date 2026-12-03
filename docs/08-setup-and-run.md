# 08 · Setup and run

## Requirements
* Python 3.10+ (3.11/3.12 recommended)
* Chrome or Edge for the voice demo
* Optional, for the live AI model: [Ollama](https://ollama.com) (free). 8 GB RAM minimum; a GPU makes it fast.

## 1. Start in offline mode (2 minutes)
**Windows:** double-click `ai-service\start.bat`, or:
```bat
cd ai-service
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
python -m uvicorn app.main:app --port 8100
```
**macOS/Linux:** `cd ai-service && ./start.sh`

Open **http://localhost:8100/demo**. The badge top-right shows *Offline mode*. Everything works: grounded answers with
citations, mistake detection, Learner Memory, drills, speaking roleplays and reports. Replies are template-based.

## 2. Turn on the live AI model (free, local)
```bash
# after installing Ollama
ollama pull qwen2.5:7b      # tutor model (~4.7 GB). Smaller PC: qwen2.5:3b
ollama pull bge-m3          # multilingual embeddings (~1.2 GB)
```
Restart the service (or call `POST /v1/admin/providers/refresh` as a teacher). The badge shows **Live AI · qwen2.5:7b**.
Because the embedding model changed, re-index once:
```bash
curl -X POST http://localhost:8100/v1/admin/reindex/tut_demo_german -H "X-Tenant-Id: germanleap" -H "X-User-Id: tch_anna" -H "X-User-Role: teacher"
```
(or delete `ai-service/data/leaptutor.db` and restart, which re-seeds with the new embeddings).

Any Ollama chat model works. Set `OLLAMA_MODEL` in `.env`. Pick a multilingual instruct model; test German quality
with the demo script before showing the client.

## 3. Optional: hosted model
Set in `.env`: `LLM_PROVIDER=openai_compatible`, `OPENAI_BASE_URL`, `OPENAI_API_KEY`, `OPENAI_MODEL`.
Works with OpenAI, Groq, OpenRouter, Together, or a local LM Studio / vLLM server.

## 4. Demo accounts (seeded)
| Identity | Role | Notes |
|---|---|---|
| `stu_aarav` | student | A2, 2 weeks: 3 chats, 3 speaking sessions, 2 tests: richest Learner Memory |
| `stu_priya` | student | brand new: use for the live "watch memory build" moment |
| `stu_rohan` | student | B1, Ausbildung interview prep; has an open question for the teacher |
| `stu_meera`, `stu_sneha`, `stu_karan`, `stu_fatima`, `stu_arjun` | student | smaller histories (WG, restaurant, train, Bürgeramt) for Class Insights |
| `tch_anna` | teacher | Tutor Studio, escalations, class insights |
Tenant `germanleap`, tutor `tut_demo_german`. Reset all demo data: stop the server, delete `ai-service/data/leaptutor.db`.

## 5. Tests
```bash
cd ai-service
python -m pytest -q          # 59 tests: rules golden set, tenant isolation, permissions, grounding, memory, real-time events, speaking stream, tests, caches
```

## 6. Configuration reference
See `ai-service/.env.example`. Main settings: `LLM_PROVIDER`, `OLLAMA_MODEL`, `EMBED_PROVIDER`, `SERVICE_KEY`,
`MIN_RELEVANCE`, `STUDENT_DAILY_MESSAGE_LIMIT`, `DB_PATH`, `SEED_DEMO_DATA`.

## 7. Troubleshooting
| Symptom | Fix |
|---|---|
| Badge says Offline although Ollama runs | `ollama list` must show the exact `OLLAMA_MODEL`; then refresh providers |
| Orb doesn't hear me | Use Chrome/Edge, allow microphone; the page must be `localhost` or HTTPS |
| AI interrupts itself | Laptop speakers feed back into the mic: use headphones or untick *Interrupt the AI by talking* |
| Old database after update | Delete `ai-service/data/leaptutor.db` to get the new v0.2 seed data |
| No German voice | Install a German voice in Windows Settings → Time & Language → Speech |
| Answers ignore new course file | Check the source shows `ready` in Tutor Studio; use the retrieval tester |
