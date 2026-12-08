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

## Teacher mode (v0.4): explains in English, you repeat, it corrects
The roleplays above speak only German. The `teacher` scenario (listed first) behaves like a human tutor instead:

```
Student: "How do I say good morning in German?"                        (recognised in English)
Teacher: "In German we say Guten Morgen. The g in Morgen is hard, like in go. Now you try: Guten Morgen"
Student: "guten morgan"                                                 (recognised in German)
Teacher: "Almost! I didn't quite catch morgen. Tip: the r comes from the back of the throat. Try again: Guten Morgen"
Student: "Guten Morgen"   ->   Teacher: "Perfect, Guten Morgen sounded right! ..."
```

* **Markup:** the reply wraps German in `<de>…</de>` and the phrase to repeat in `<practice>…</practice>`. The client
  speaks English parts with an English voice and German parts with a German voice at 85 % speed
  (`demo/voice.js` → `segments()`). The sentence splitter never cuts inside a tag.
* **Listening language switches:** English (`speech_lang`) for questions; German (`target_lang`) for the next turn
  whenever a `<practice>` phrase is pending (`done` event → `practice`).
* **Checking the attempt:** `pronunciation_check` compares target and transcript word by word (`speaking/teacher.py`
  → `evaluate`). Pass = every word heard (one slip allowed in phrases of 4+ words). Max 3 tries, then the phrase goes
  to "practise again" in the report. A different sentence (3+ words, no match) is treated as a new question.
* **Course books (RAG):** `POST /v1/speaking/sessions` takes `tutor_id`; each turn searches that tutor's sources
  (same hybrid search as the text tutor) and the prompt teaches from them. The `feedback` event lists the sources.
* **Offline mode:** without a working OpenAI key a built-in phrasebook (~25 everyday phrases with sound tips) keeps the
  lesson working; the books are only used with a model.
* **Limit:** browser speech recognition returns words, not sounds. A clearly wrong sound shows up as a wrong word and
  is caught; a slight accent is not. Phoneme-level scoring needs a pronunciation-assessment service (see below).
* **Loading books:** put files in `ai-service/books/`, run `scripts/ingest_books.py` (see `books/README.md`).

## Listening and corrections (v0.5)
- **What it compares:** the target phrase against up to 5 recognition hypotheses from the browser; the best one wins.
- **Noise it forgives:** split or joined words ("Ent schuldigung"), digits, missing umlauts, extra words, and spellings
  that sound the same in German (Kölner Phonetik: "Kaffe" = "Kaffee").
- **Mistakes it catches:** a word heard with a different sound ("hello" for "Hallo", "ish" for "ich", "coffee" for
  "Kaffee", "dank" for "Danke"). Each gets a diagnosis: which sound, what was heard, one tip.
- **How the teacher corrects:** what it heard, the right word, the tip, the word alone, then the whole phrase again
  (max 3 tries). A correct answer with a slightly off sound gets one short polish.
- **Turn-taking:** reply parts are queued together (no gaps), the turn passes back with a chime the moment speech
  ends, and the learner's turn ends 0.65 s after they stop talking (0.25 s once the practice phrase is complete).
- **Limit:** browser recognition gives words, not sounds, so subtle accent is not judged. For phoneme-level scoring
  later: Azure Pronunciation Assessment or a wav2vec2 phoneme model behind the same `pronounce.check()` interface.

## Scenarios (prototype)
| id | Level | Situation | Goals |
|---|---|---|---|
| `teacher` | A1–A2 | One-to-one lesson in English with Anna | ask, repeat, get corrected (teacher mode) |
| `baeckerei` | A1 | Bakery in Munich | greet, order, ask price, say goodbye |
| `arzttermin` | A2 | Phoning a doctor's practice | name, symptoms, appointment time, insurance |
| `ausbildung_interview` | B1 | Nursing Ausbildung interview | introduce, motivation, experience, ask a question |
| `restaurant` | A1 | Restaurant in Cologne | drink, dish, question, bill |
| `bahnhof` | A1 | Train ticket in Frankfurt | destination, time, single/return, platform |
| `wohnung` | A2 | WG room viewing in Berlin | introduce, rent, move-in date, WG life |
| `anmeldung` | A2 | Address registration at the Bürgeramt | purpose, documents, address, ask to repeat |
| `free_talk` | A1–B1 | Chat with Lena (greets returning learners) | open conversation |

## Safety, limits, consent, settings, history (v0.7)
| Area | Behaviour | Code | Tests |
|---|---|---|---|
| Safety (red line, AI-FR-08) | Same `check_input` as chat on the transcript, every alternative and the topic. Distress: stop the roleplay, English reply with helpline, session → `paused_safety`, hand-over with the last 5 turns, `ai.safety.escalated` | `speaking/engine.py` → `screen`, `_safety_stream`; `tutor/engine.py` → `escalate` | `test_v07_voice_safety.py` |
| Usage (AI-FR-06, AI-AC-05) | Each turn is metered on the server clock (gap since the last turn, max 5 min). Shared daily counter with chat; voice minutes per student/day and per tenant/month; soft warning, hard stop 429 that ends the session with its report; one admin notification per period | `app/usage.py` | `test_v07_usage_limits.py` |
| Input caps | `target`/`heard` ≤ 300 chars, each alternative ≤ 1000 chars → 422 | `api/schemas.py` | `test_v07_input_caps.py` |
| Consent (AI-FR-10) | Active `voice_processing` consent needed to start; guardian-only tenants | `app/consent.py`, `api/consents.py` | `test_v07_consent.py` |
| Settings | `duration_min` 1–30, `difficulty` A1/A2/B1, `topic` (free talk). Time up → closing line, report | `speaking/engine.py` → `_session_settings`, `_time_up_stream` | `test_v07_session_settings.py` |
| History | `GET /v1/speaking/sessions` (cursor) and `/sessions/{id}` | `speaking/engine.py` → `list_sessions`, `get_session` | `test_v07_practice_history.py` |

## Flutter client contract (v0.7)
The app calls the backend's `/api/ai/*` proxy, which forwards to the endpoints below with the identity headers.

**1. Consent before the first voice session**
* `GET /v1/consents` → `required.voice_processing` = `{ active, version, guardian_required }`.
* If `active` is false, show a plain-language screen (what is processed: the words recognised on the device, not
  audio; why; how to withdraw). On agree: `POST /v1/consents` `{ type: "voice_processing", version, granted_by }`,
  where `granted_by` is `guardian` when `guardian_required` is true (show "a parent or guardian must agree").
* A 403 with `detail.code == "consent_required"` from `POST /v1/speaking/sessions` means: show the same screen.
* Offer "Withdraw" in settings: `DELETE /v1/consents/voice_processing`.

**2. Starting a session** `POST /v1/speaking/sessions` `{ scenario_id, duration_min?, difficulty?, topic? }`.
Read `settings` from the response; show a countdown from `duration_min` if you like (the server decides the end).

**3. Speech on the device**
* STT: `speech_to_text` with `localeId: 'de_DE'` for roleplays; in teacher mode listen in `en_US` until a
  `practice` phrase is pending (`done.practice`), then in `de_DE`. Send `text`, `confidence` and up to 5
  `alternatives` (each ≤ 1000 chars), plus `speech_ms` / `wait_ms` if known (used for the report only; billing uses
  the server clock).
* TTS: `flutter_tts`, `setLanguage('de-DE')` by default. If a `sentence` event has `lang` (e.g. `en-US`), use that
  language for that sentence. In teacher mode split `<de>…</de>` parts to the German voice (see `segments()` in
  `demo/voice.js`).

**4. Stream events** (`POST /v1/speaking/sessions/{id}/turns/stream`)
| Event | What the app does |
|---|---|
| `feedback` | Show corrections and goals. If `usage_warning` is not null, show its `message` as a small banner |
| `sentence` | Speak it now (honour `lang`) |
| `safety` | **Stop listening and speaking at once.** Show `message` with a support panel (helpline, "your teacher has been told"). Do not resume the conversation; offer to leave the room |
| `done` | `session_paused: true` → stay stopped. `session_ended: true` → wait until TTS is quiet, then show `report` |

**5. Limits** A 429 with `detail.code == "usage_limit"`: stop listening, show `detail.message` (do not retry). If
`detail.report` is present the session was ended; show the report. 429 can come from start or from any turn.

**6. History** `GET /v1/speaking/sessions?limit=20` and follow `next_cursor`; `GET /v1/speaking/sessions/{id}` for
transcript and report.

**Open questions for the client:** who confirms guardian identity (needs a Parent role and age from the LMS; today
`granted_by` is asserted by the app), whether staff are exempt from limits (they are today), the real voice-minute
budgets per plan, and the maximum session length per scenario (30 minutes for all today).

## Browser support
Speech recognition: Chrome and Edge (desktop and Android). Firefox has none, and Safari support is partial. The UI
falls back to typing. Note: Chrome's recognition processes audio on Google's servers, so mention this in the privacy notice.

## Mobile app (frontend team, Flutter)
Same API. Flutter app (client's choice): STT `speech_to_text` (`localeId: 'de_DE'`), TTS `flutter_tts` (`setLanguage('de-DE')`).
See the **Flutter client contract** above for consent, 429, `safety` and `usage_warning`.

## Production upgrade path (when budget allows)
| Need | Upgrade |
|---|---|
| Lower latency, barge-in, server-side control | LiveKit Agents (WebRTC) with streaming STT → LLM → TTS |
| Free/self-hosted STT | `faster-whisper` (large-v3) on a GPU server |
| Free/self-hosted TTS | Piper (German voices) or Coqui XTTS |
| Real pronunciation scoring | Azure Pronunciation Assessment or a phoneme model (wav2vec2) |
| Audio for review | Record learner track to object storage; retention 30 days |
The API shape (`sessions`, `turns`, `end`) stays the same, so the apps don't change.
