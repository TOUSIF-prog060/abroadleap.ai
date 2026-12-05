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
