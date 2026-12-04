# ADR-006 · Voice: on-device VAD, sentence streaming, barge-in

**Status:** accepted · 2026-12-04

**Context.** Voice practice must feel like a conversation with a teacher (no push-to-talk, fast replies,
interruptible) for thousands of users without paid speech APIs.

**Decision.**
1. Voice activity detection and endpointing run **on the device** (Web Audio RMS + adaptive noise floor; 0.8 s
   endpoint, 1.1 s for A1–A2). Zero server cost, no audio upload by our code.
2. The server streams a spoken turn as `feedback` (rules + goals, ~3 ms) → `sentence` events → `done`. The client
   speaks sentence 1 while sentence 2 is generated.
3. Barge-in: sustained voice above a raised threshold while the AI speaks cancels TTS and aborts the server stream;
   the next request carries `interrupted: true`.
4. A watchdog advances the speech queue if a browser never fires `onend`.

**Consequences.** + About 1–2 s from end of speech to the reply with a real model; ~3 ms for feedback. + Same protocol
for web and mobile (Flutter speech packages). − Echo on laptop speakers can trigger barge-in (mitigated: echo
cancellation, higher threshold, toggle, headphones advice). − Recognition quality depends on the browser/OS engine.
