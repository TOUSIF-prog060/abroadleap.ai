# 07 · Speaking Room (voice conversation)

Code: `ai-service/app/speaking/`, client voice in `ai-service/demo/app.js`

## Prototype design (free, no keys)
```
Browser mic ─► Web Speech API (speech-to-text, de-DE) ─► transcript + confidence
            ─► POST /v1/speaking/sessions/{id}/turns
                 1. save learner turn
                 2. rule analysis → corrections → Learner Memory (channel = speaking)
                 3. goal detection (regex triggers, deterministic)
                 4. reply: LLM in character (or offline script) with RECAST corrections
            ◄─ AI text ─► speechSynthesis (de-DE voice, adjustable speed)
End ─► report: goals, words, turns, clarity (indicative), corrections, focus next, memory headline
Report ─► "Say it" ─► speech recognition ─► /pronunciation-check (word-level match)
```

## Teaching choices
* **Recasts, not interruptions:** the partner repeats the corrected phrase naturally ("Aha, einen Kaffee!"). The
  explicit explanation appears as a small card on screen and in the report.
* **Goals per scene** keep beginners on track and make progress visible (✓ live in the sidebar).
* **Short AI turns** (max 2 sentences, simple words for the level), always ending with something to answer.
* **Clarity score** is labelled *indicative*: browser recognition confidence is not a pronunciation assessment.

## Scenarios (prototype)
| id | Level | Situation | Goals |
|---|---|---|---|
| `baeckerei` | A1 | Bakery in Munich | greet, order, ask price, say goodbye |
| `arzttermin` | A2 | Phoning a doctor's practice | name, symptoms, appointment time, insurance |
| `ausbildung_interview` | B1 | Nursing Ausbildung interview | introduce, motivation, experience, ask a question |
| `free_talk` | A1–B1 | Chat with Lena | open conversation |

## Browser support
Speech recognition: Chrome and Edge (desktop and Android). Firefox has none, and Safari support is partial. The UI
falls back to typing. Note: Chrome's recognition processes audio on Google's servers, so mention this in the privacy notice.

## Mobile apps (frontend team)
Same API. Device STT: `expo-speech-recognition` or `@react-native-voice/voice`; TTS: `expo-speech` with `language: 'de-DE'`.

## Production upgrade path (when budget allows)
| Need | Upgrade |
|---|---|
| Lower latency, barge-in, server-side control | LiveKit Agents (WebRTC) with streaming STT → LLM → TTS |
| Free/self-hosted STT | `faster-whisper` (large-v3) on a GPU server |
| Free/self-hosted TTS | Piper (German voices) or Coqui XTTS |
| Real pronunciation scoring | Azure Pronunciation Assessment or a phoneme model (wav2vec2) |
| Audio for review | Record learner track to object storage; retention 30 days |
The API shape (`sessions`, `turns`, `end`) stays the same, so the apps don't change.
