# ADR-003 · Learner Memory uses rules first, LLM second

**Status:** accepted · 2026-12-04

**Context.** Learner Memory writes to a student's permanent record. A wrong correction is worse than a missed one, and
small local LLMs tag grammar errors inconsistently.

**Decision.** A deterministic rule detector for high-frequency patterns runs synchronously (instant, offline, tested
for false positives). An LLM detector runs in the background for everything else, and its output is validated: the
quoted words must exist in the learner's text, the fix must differ, categories are restricted to the taxonomy.

**Consequences.** + Reliable core, instant feedback, works offline. + Every memory entry records its detector.
− Rules are per language and need maintenance with golden tests.
