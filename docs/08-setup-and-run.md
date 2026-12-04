# 08 · Setup and run

## Requirements
* Python 3.10+ (3.11/3.12 recommended)
* Chrome or Edge for the voice demo
* An **OpenAI API key** (platform.openai.com → API keys) with some credit. Without a key, everything still runs in
  offline mode (rules + templates).

## 1. Start (2 minutes)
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

## 2. Connect ChatGPT
Open `ai-service/.env` (created from `.env.example`) and set:
```
OPENAI_API_KEY=sk-...your key...
OPENAI_MODEL=gpt-4.1-mini
```
Restart the service. The badge top-right shows **ChatGPT · gpt-4.1-mini**, and `/v1/health` shows `"provider": "openai"`.
If the key is wrong, has no credit, or the model isn't available to it, the service runs offline and `/v1/health` →
`note` says why.

Because the embedding model changed (offline → OpenAI), delete `ai-service/data/leaptutor.db` once and restart; it
re-seeds with OpenAI embeddings. (Or call `POST /v1/admin/reindex/tut_demo_german` as a teacher.)

**Choosing a model** (`OPENAI_MODEL`):
| Model | Use when |
|---|---|
| `gpt-4.1-mini` (default) | Best balance for a live tutor and voice: fast first word, good German, low cost |
| `gpt-4.1` | Higher quality answers, higher cost |
| `gpt-5-mini` / `gpt-5` | Reasoning models: stronger analysis but slower first word; set `OPENAI_REASONING_EFFORT=minimal` or `low` |
Optionally set `OPENAI_MODEL_BACKGROUND` to a different model for background jobs (mistake analysis, drills).
Check OpenAI's model list and prices before choosing; names and prices change.

**Never commit `.env`.** It's in `.gitignore`. Share keys with teammates through a password manager, not chat or git.

## 3. Cost control
Each tutor message is one model call (plus one small background call for mistake analysis); speaking turns are short
(≤120 output tokens). Rules, tests and drills need no model call. Track usage in **Class Insights → AI usage** or
`GET /v1/admin/usage`, set a monthly budget limit in the OpenAI dashboard, and use `STUDENT_DAILY_MESSAGE_LIMIT`.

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
See `ai-service/.env.example`. Main settings: `OPENAI_API_KEY`, `OPENAI_MODEL`, `OPENAI_MODEL_BACKGROUND`, `EMBED_PROVIDER`, `SERVICE_KEY`,
`MIN_RELEVANCE`, `STUDENT_DAILY_MESSAGE_LIMIT`, `DB_PATH`, `SEED_DEMO_DATA`.

## 7. Troubleshooting
| Symptom | Fix |
|---|---|
| Badge says Offline although a key is set | Open `/v1/health` → `note` (invalid key, no credit/quota, model not available); fix `.env`, restart |
| Orb doesn't hear me | Use Chrome/Edge, allow microphone; the page must be `localhost` or HTTPS |
| AI interrupts itself | Laptop speakers feed back into the mic: use headphones or untick *Interrupt the AI by talking* |
| Old database after update | Delete `ai-service/data/leaptutor.db` to get the new v0.2 seed data |
| No German voice | Install a German voice in Windows Settings → Time & Language → Speech |
| Answers ignore new course file | Check the source shows `ready` in Tutor Studio; use the retrieval tester |
