# 06 · Learner Memory: the signature feature

> **Pitch:** most AI tutors forget the student when the chat closes. LeapTutor remembers **every mistake, in every
> channel**, understands which *pattern* it belongs to, and turns it into personal practice. The tutor, the speaking
> partner and the teacher all see the same picture.

Code: `ai-service/app/memory/`

## 1. Concepts
| Concept | Meaning | Table |
|---|---|---|
| **Evidence** | One concrete mistake: what was said, the fix, why, where (chat/speaking/drill/writing/test), who detected it | `learner_errors` |
| **Pattern** | A learnable category, e.g. *Perfekt with sein*, *Accusative masculine* | `taxonomy.py` |
| **Error DNA** | Per student × pattern: mastery 0–1, error and correct counts, review schedule | `skill_memory` |
| **Personal drill** | Practice built from the student's own sentences, then bank items, then LLM items | `drills` |

## 2. Detection: rules first, LLM second (ADR-003)
* **Rule detector** (`rules_de.py`), 11 German A1–A2 patterns: Perfekt with sein, verb-second, dative prepositions,
  accusative masculine, nach/zu Hause, *mir ist kalt*, noun capitalisation, verb-final after weil/dass/wenn,
  separable verbs, modal + infinitive at the end, age with *sein*.
  * Instant and free, so the correction appears **in the same tutor reply**.
  * Tuned against false positives (golden tests in `tests/test_rules.py`), e.g. "Ich habe das Auto gefahren" and
    "Ich bin nach Hause gegangen" are correct and are not flagged.
  * Also detects **correct use** of a pattern, which raises mastery without any drill.
* **LLM detector** (`extractor.deep_analyse`) runs in the background with a real model. It finds conjugation, gender,
  word-choice and spelling errors. **Validation:** the quoted wrong words must appear in the student's message and the fix
  must differ; categories outside the taxonomy become `other`; patterns already found by rules are skipped.

## 3. Mastery model (simple and explainable)
```
start                     mastery = 0.50
mistake (any channel)     mastery = max(0.05, mastery − 0.12);  review due now;  interval = 1 day
correct use in chat/voice mastery += 0.08 × (1 − mastery)
correct test answer      mastery += 0.12 × (1 − mastery)
correct drill answer      mastery += 0.20 × (1 − mastery);  interval × 2.5 (max 30 days)
status                    needs_work < 0.40 ≤ improving < 0.75 ≤ strong   (never-wrong patterns = strong)
priority                  (1 − mastery) × (1 + ln(1 + errors)) × recency boost (up to 2× for the last 14 days)
```
It is deliberately transparent so teachers can trust it. A Bayesian Knowledge Tracing model can replace it later
behind the same `store` functions.

## 4. How the memory is used
| Where | How |
|---|---|
| Tutor prompt | `memory_brief_for_prompt`: top 3 weak patterns with a real example + strong patterns to praise |
| Tutor reply (offline) | "This is the same *Perfekt with sein* pattern we've seen 4 times now…" |
| Speaking partner | Weak patterns are passed to the roleplay prompt to practise naturally |
| Drills | Due and weak patterns first; *fix your own sentence* items first |
| Speaking report | "Focus next" + memory headline |
| Teacher | Class overview: which patterns hurt the most students; who needs attention |
| LMS backend | `POST /v1/memory/{student}/analyse` adds homework and test answers to the same memory |

## 5. Why this is different
* **Cross-channel:** one memory for typing, speaking, homework and drills. A mistake made out loud on Monday
  shows up as a drill on Tuesday and as a watch-point in Wednesday's chat.
* **Personal material:** "You wrote: *Wir haben zu spät gekommen*, write it correctly" is far more memorable than a
  generic exercise.
* **Evidence-based:** every mastery number can be traced back to concrete sentences (teachers can audit it).
* **Works without paid AI:** the core loop runs on rules; the LLM deepens it when available.

## 6. Real-time and episodic memory (v0.2)
* **Real-time:** every write publishes an event; `GET /v1/memory/{student}/stream` (SSE) pushes it to every open
  screen. A mistake spoken on the phone updates the Error DNA on the laptop within milliseconds (demo: two tabs).
* **Episodic memory:** `store.recent_sessions` summarises the last chats, speaking sessions and their patterns. It is
  injected into tutor and speaking prompts, and a new conversation opens with *"Welcome back! Last time …"*.
* **Past conversations:** listed, resumable and kept across devices (`/v1/conversations`).
* **Learning journey:** chats, speaking sessions and tests in one timeline (`/v1/memory/{student}/journey`).
* **Tests feed memory:** every practice-test answer is evidence (`channel = test`); the adaptive test is built from
  the weakest / due patterns.

## 7. Extending to a new language or course
1. Add categories to `taxonomy.py` (id, label, rule, example, drill bank).
2. Add a rule module (e.g. `rules_en.py` for IELTS English) and route it in `extractor.analyse_now` by language.
3. Add golden tests (errors and false-positive cases) before enabling.
