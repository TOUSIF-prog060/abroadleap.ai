# ADR-002 · Local-first AI providers, no API key required

**Status:** superseded by ADR-007 (v0.3: ChatGPT via the OpenAI API) · 2026-12-04

**Context.** The prototype must run without paid API keys, and the demo must never fail in front of the client.

**Decision.** A provider gateway with three interchangeable providers: Ollama (free local models), any
OpenAI-compatible endpoint (optional), and a deterministic offline provider. `auto` mode selects the first healthy one;
any provider error before the first token falls back to offline. Every engine supplies an offline answer for its task.

**Consequences.** + Zero cost, works on a laptop, no vendor lock-in, data stays local. + Demo is failure-proof.
− Local 7B models are weaker than frontier APIs (mitigated by rules + grounding). − Offline replies are template-based.
