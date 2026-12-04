# ADR-004 · Speech runs on the device in the prototype

**Status:** accepted · 2026-12-04

**Context.** Voice conversation needs speech-to-text and text-to-speech. Server-side options cost money or need a GPU.

**Decision.** The client does STT/TTS (browser Web Speech API; Flutter speech packages on mobile) and sends transcripts
plus recognition confidence to `/v1/speaking/*`. The AI service owns the conversation logic, corrections, goals and reports.

**Consequences.** + Free, simple, works today in Chrome/Edge/Android. + The API stays the same when we move to
server-side voice (LiveKit + Whisper + Piper). − Browser support varies; confidence is only an indicative clarity signal,
not real pronunciation scoring.
