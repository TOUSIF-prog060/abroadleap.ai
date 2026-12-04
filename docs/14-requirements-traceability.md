# 14 · Client requirements traceability (AI only)

Source of truth: `docs/client-requirements/SKILL.md` (distilled from the five client documents). Status of the
LeapTutor AI service v0.3 against it. ✅ done · 🟡 partial · ❌ not built · ⚠️ built ahead of client priority.

## A. Functional requirements (Master Blueprint §17)
| ID | Requirement | Status | Where / what's missing |
|---|---|---|---|
| AI-FR-01 | Single AI gateway used by all modules | 🟡 | Separate AI service + provider gateway ✅. Missing: client API paths `/ai/*`, the "service name + actor + context refs" call contract, async job IDs |
| AI-FR-02 | Knowledge base with ownership, versioning, expiry, brand scope | 🟡 | Upload, chunking, hybrid search, checksum ✅. Missing: **brand**, owner, version, **expiry**, level, language, rights status, re-rank, unanswered-question review |
| AI-FR-03 | Cite sources, admit no source | ✅ | `tutor/engine`, validated citations · test AI-AC-01/02 |
| AI-FR-04 | Learner context with data minimisation | 🟡 | Error memory + episodes ✅, no fees/IDs/notes sent ✅. Missing: course level, target exam + date, goals/pathway, test results by skill (from LMS/Test Portal), **memory consent** |
| AI-FR-05 | Adapters, routing, fallback, prompt versions | 🟡 | OpenAI adapter + offline fallback + live/background model ✅, config-only model names ✅. Missing: task-class routing table, retries, stored `prompt_version` per call, structured-output validation everywhere |
| AI-FR-06 | Per-tenant and per-user limits and dashboards | 🟡 | Per-student daily message limit + usage log ✅. Missing: **per-tenant budgets**, monthly limits, soft/hard limits, cost estimate, voice minutes, admin alert |
| AI-FR-07 | Generated content draft until approved | 🟡 | AI-written drills disabled until review exists (test AI-AC-04). Missing: review queue for generators |
| AI-FR-08 | Handover with context | 🟡 | Ask-my-teacher, teacher reply, distress escalation ✅. Missing: **ticket with transcript summary + learner context**, handover hours/queue, counsellor target |
| AI-FR-09 | 14 services configurable per brand | ❌ | No brand model, no per-brand on/off, tone, languages, banned topics |
| AI-FR-10 | Voice tutor and speaking practice | ⚠️✅ | Built (voice orb, 8 roleplays, report). Client tier: Advanced / Future. Missing: **recording consent**, configurable duration/topic/difficulty, practice history, voice-minute metering |
| TST-FR-13 | AI question drafting + evaluation with override | ❌ | Test Generator and Answer Evaluator not built |

## B. Acceptance criteria
| ID | Status | Test |
|---|---|---|
| AI-AC-01 cited when covered | ✅ | `test_AI_AC_01_covered_question_cites_source` |
| AI-AC-02 no source → say so + offer handover | ✅ | `test_AI_AC_02_...` |
| AI-AC-03 no cross-tenant/brand incl. injection | 🟡 | `test_AI_AC_03_...` covers tenants; **brand** scope missing (no brand model yet) |
| AI-AC-04 generated questions hidden until approval | ✅ (by disabling) | `test_AI_AC_04_...` |
| AI-AC-05 limit → stop gracefully + notify admin | 🟡 | 429 stop ✅; admin notification ❌ |
| AI-AC-06 evaluator agreement threshold | ❌ | Needs Answer Evaluator + calibration set |

## C. The 14 services
| Service | Tier | Status |
|---|---|---|
| Knowledge Base | Must | 🟡 (see AI-FR-02) |
| Doubt Solver | Must | 🟡 Tutor answers grounded doubts; missing: image/document/audio inputs, **hidden during live exams**, doubt→FAQ |
| Notes Generator | Must | ❌ |
| Test Generator (question drafts) | Must | ❌ |
| Usage controls | Must | 🟡 (see AI-FR-06) |
| Personal Tutor (with memory) | Advanced | ✅ Learner Memory, Error DNA, drills, episodic memory (needs memory consent + editable profile) |
| Answer / Writing Evaluator | Advanced | ❌ |
| Learning Path Generator | Advanced | ❌ (memory data is ready to feed it) |
| Counsellor | Advanced | ❌ |
| Admin Copilot | Advanced | ❌ |
| Performance Analyst | Advanced | 🟡 Class insights + per-student evidence |
| Voice Tutor | Advanced/Future | ⚠️✅ built early |
| Interviewer | Future | 🟡 Ausbildung interview roleplay |
| Course Creator, Class Summarizer | Advanced | ❌ |

## D. Built beyond client scope (keep, but position correctly)
| Item | Client view | Decision |
|---|---|---|
| Practice Tests module (question bank, grading) | Tests and question bank belong to **Test Portal M2 (P2)** | Keep as **demo/prototype only**. In production M2 owns tests; the AI service consumes `attempt.submitted` and drafts questions (TST-FR-13). |
| Voice orb Speaking Room | Voice is Advanced/Future | Keep (strong demo); release slot to confirm with the client |
| Demo UI | Frontend team builds real UI (Next.js + **Flutter**) | Reference implementation only |

## E. Recommended next build (follows the client's "Must, first AI release")
1. **Knowledge base metadata:** brand, owner, version, expiry, level, language, rights; brand filter before retrieval;
   expiry job; unanswered-question log (AI-FR-02, AI-AC-03 brand).
2. **Usage controls:** per-tenant and per-user daily/monthly limits, soft/hard thresholds, estimated cost, voice
   minutes, `ai.usage.threshold_reached` event + admin notification (AI-FR-06, AI-AC-05).
3. **Notes Generator:** `/ai/generate/notes` async job → draft → teacher edit/approve → publish (AI-FR-07).
4. **Test Generator:** `/ai/generate/questions` → drafts with answers + explanations, duplicate check, reviewer approval,
   export to Test Portal (TST-FR-13, AI-AC-04).
5. **Client API surface + permissions:** `/ai/chat`, `/ai/knowledge`, `/ai/usage`, `/ai/feedback`, `/ai/handover`,
   `/ai/settings` and `ai.*` permissions; handover ticket with transcript summary (AI-FR-01, AI-FR-08).
6. Then Advanced: brand settings (AI-FR-09), writing evaluator with calibration (AI-AC-06), learning path, consent for
   memory and voice.
