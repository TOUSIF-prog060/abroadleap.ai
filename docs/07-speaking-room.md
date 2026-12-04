# 07 · Speaking Room (voice conversation)

Code: `ai-service/app/speaking/`, client voice in `ai-service/demo/app.js`

## Voice orb: conversation that feels like talking (v0.2)

The Speaking Room is hands-free, like ChatGPT's voice mode:

| State | Orb | What happens |
|---|---|---|
| listening | blue, reacts to your voice level | mic open, on-device VAD watches for speech |
| hearing | brighter blue | you are talking; live caption shows what was understood |
| thinking | violet, breathing | your turn ended 0.8 s after you stopped (1.1 s for A1–A2) |
| speaking | violet→pink, pulsing with the voice | AI speaks sentence by sentence; **talk over it to interrupt** |
| paused | grey | tap the orb to resume |

Teacher-like behaviour: after 9 s of silence the partner says *"Kein Stress, nimm dir Zeit."*; after 22 s it offers a
phrase you could say. Corrections appear as a small pop-up above the orb (from the instant `feedback` event) and in
the transcript, while the partner recasts naturally in speech. A latency chip shows *end of your speech → first AI
word* for every turn.

Implementation: `demo/voice.js` (`VoiceConversation` + `Orb`), endpoint `POST /v1/speaking/sessions/{id}/turns/stream`.
Echo: `getUserMedia` uses echo cancellation, and the barge-in threshold is 2.4× higher while the AI speaks; with laptop
speakers some voices can still self-interrupt, so the *Interrupt by talking* toggle exists (headphones recommended).
Watchdog: if a browser never fires the end-of-speech event, the next sentence starts after the expected duration.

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
| `restaurant` | A1 | Restaurant in Cologne | drink, dish, question, bill |
| `bahnhof` | A1 | Train ticket in Frankfurt | destination, time, single/return, platform |
| `wohnung` | A2 | WG room viewing in Berlin | introduce, rent, move-in date, WG life |
| `anmeldung` | A2 | Address registration at the Bürgeramt | purpose, documents, address, ask to repeat |
| `free_talk` | A1–B1 | Chat with Lena (greets returning learners) | open conversation |

## Browser support
Speech recognition: Chrome and Edge (desktop and Android). Firefox has none, and Safari support is partial. The UI
falls back to typing. Note: Chrome's recognition processes audio on Google's servers, so mention this in the privacy notice.

## Mobile app (frontend team, Flutter)
Same API. Flutter app (client's choice): STT `speech_to_text` (`localeId: 'de_DE'`), TTS `flutter_tts` (`setLanguage('de-DE')`).

## Production upgrade path (when budget allows)
| Need | Upgrade |
|---|---|
| Lower latency, barge-in, server-side control | LiveKit Agents (WebRTC) with streaming STT → LLM → TTS |
| Free/self-hosted STT | `faster-whisper` (large-v3) on a GPU server |
| Free/self-hosted TTS | Piper (German voices) or Coqui XTTS |
| Real pronunciation scoring | Azure Pronunciation Assessment or a phoneme model (wav2vec2) |
| Audio for review | Record learner track to object storage; retention 30 days |
The API shape (`sessions`, `turns`, `end`) stays the same, so the apps don't change.
