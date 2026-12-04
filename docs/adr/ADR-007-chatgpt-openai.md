# ADR-007 · Use ChatGPT models via the OpenAI API (replaces local Ollama)

**Status:** accepted · 2026-12-04 · supersedes ADR-002

**Context.** The prototype ran local models through Ollama. For the client product we want the answer quality,
German fluency and zero GPU operations of ChatGPT models, and a setup teammates can run with one key.

**Decision.**
* The only AI provider is the **OpenAI API**: `OPENAI_MODEL` (default `gpt-4.1-mini`, fast first word for voice) for
  live tasks, optional `OPENAI_MODEL_BACKGROUND` for background analysis/drills, `text-embedding-3-small` for search.
* Reasoning models (`gpt-5*`, `o*`) are supported: `reasoning_effort` instead of `temperature`, larger token budget.
* The **offline provider stays** as an automatic fallback (no key, bad key, outage), so the product never breaks.
* Keys live only in `ai-service/.env` / the deployment's secret store, never in git.

**Consequences.** + Better replies and mistake analysis; no GPU to run; scales with OpenAI rate limits. + Same API
for the other teams (nothing changes for them). − Per-token cost (mitigated: rules, cached briefs, deterministic tests,
short voice outputs, quotas, usage metering). − Student text is sent to OpenAI: mention it in the privacy notice;
API data is not used for training by default (confirm current terms with the client).
