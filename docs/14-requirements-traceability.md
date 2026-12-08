# 14 · Client requirements traceability (AI only)

Source of truth: `docs/client-requirements/SKILL.md` (distilled from the five client documents). Status of the
LeapTutor AI service v0.7 against it. ✅ done · 🟡 partial · ❌ not built · ⚠️ built ahead of client priority.

## A. Functional requirements (Master Blueprint §17)
| ID | Requirement | Status | Where / what's missing |
|---|---|---|---|
| AI-FR-01 | Single AI gateway used by all modules | 🟡 | Separate AI service + provider gateway ✅. Missing: client API paths `/ai/*`, the "service name + actor + context refs" call contract, async job IDs |
| AI-FR-02 | Knowledge base with ownership, versioning, expiry, brand scope | 🟡 | Upload, chunking, hybrid search, checksum ✅. Missing: **brand**, owner, version, **expiry**, level, language, rights status, re-rank, unanswered-question review |
| AI-FR-03 | Cite sources, admit no source | ✅ | `tutor/engine`, validated citations · test AI-AC-01/02 |
| AI-FR-04 | Learner context with data minimisation | 🟡 | Error memory + episodes ✅, no fees/IDs/notes sent ✅. Missing: course level, target exam + date, goals/pathway, test results by skill (from LMS/Test Portal), **memory consent** |
| AI-FR-05 | Adapters, routing, fallback, prompt versions | 🟡 | OpenAI adapter + offline fallback + live/background model ✅, config-only model names ✅. Missing: task-class routing table, retries, stored `prompt_version` per call, structured-output validation everywhere |
| AI-FR-06 | Per-tenant and per-user limits and dashboards | 🟡 | ✅ v0.7: one daily counter for chat + voice turns, voice minutes per student/day and per tenant/month on the server clock, soft (80 %) and hard limits, `ai.usage.threshold_reached`, admin notifications, voice minutes in `/admin/usage`. Code: `app/usage.py`, `api/admin.py`. Tests: `test_v07_usage_limits.py` (`test_AI_FR_06_chat_and_voice_share_one_daily_counter`, `..._voice_minutes_hard_stop_on_server_clock`, `..._voice_minutes_ignore_client_timing`, `..._idle_gap_is_capped`). Missing: per-tenant **token/cost** budgets, monthly message limits, cost estimate |
| AI-FR-07 | Generated content draft until approved | 🟡 | AI-written drills disabled until review exists (test AI-AC-04). Missing: review queue for generators |
| AI-FR-08 | Handover with context | 🟡 | Ask-my-teacher, teacher reply, distress escalation ✅. ✅ v0.7: voice distress escalates through the same `escalate()` as chat with `channel`, session id and the last 5 turns as `context`; `ai.safety.escalated` event. Code: `tutor/engine.py` → `escalate`, `speaking/engine.py` → `_safety_stream`, `app/events.py`. Tests: `test_v07_voice_safety.py` (`test_red_line_distress_in_roleplay_stops_session_and_alerts_human`, `test_AI_FR_08_voice_safety_escalation_emits_ai_safety_escalated_event`, `test_chat_safety_escalation_uses_the_same_mechanism`). Missing: transcript **summary**, handover hours/queue, counsellor target, event relay to the platform queue |
| AI-FR-09 | 14 services configurable per brand | ❌ | No brand model, no per-brand on/off, tone, languages, banned topics |
| AI-FR-10 | Voice tutor and speaking practice | ⚠️✅ | Built (voice orb, 12 roleplays, report). Client tier: Advanced / Future. ✅ v0.7: voice consent with guardian-only tenants (`app/consent.py`, `/v1/consents`), duration/difficulty/topic, practice history (`GET /v1/speaking/sessions[/{id}]`), voice-minute metering. Tests: `test_v07_consent.py` (`test_AI_FR_10_voice_session_without_consent_is_refused_403`, `test_AI_FR_10_revoked_voice_consent_is_refused_403`, `test_AI_FR_10_guardian_only_tenant_rejects_self_consent`), `test_v07_session_settings.py`, `test_v07_practice_history.py` (`test_phase1_8_2_*`). Missing: verified guardian identity (needs Parent role + age from the LMS), audio is not recorded so no audio-recording consent yet |
| TST-FR-13 | AI question drafting + evaluation with override | ❌ | Test Generator and Answer Evaluator not built |

## B. Acceptance criteria
| ID | Status | Test |
|---|---|---|
| AI-AC-01 cited when covered | ✅ | `test_AI_AC_01_covered_question_cites_source` |
| AI-AC-02 no source → say so + offer handover | ✅ | `test_AI_AC_02_...` |
| AI-AC-03 no cross-tenant/brand incl. injection | 🟡 | `test_AI_AC_03_...` covers tenants; **brand** scope missing (no brand model yet) |
| AI-AC-04 generated questions hidden until approval | ✅ (by disabling) | `test_AI_AC_04_...` |
| AI-AC-05 limit → stop gracefully + notify admin | ✅ | `test_AI_AC_05_voice_limit_stops_and_notifies_admin`, `test_AI_AC_05_one_notification_per_period_not_per_turn`, `test_AI_AC_05_tenant_monthly_voice_budget_blocks_and_notifies` (429 with message + report, one admin notification per period, `ai.usage.threshold_reached`) |
| AI-AC-06 evaluator agreement threshold | ❌ | Needs Answer Evaluator + calibration set |

## C. The 14 services
| Service | Tier | Status |
|---|---|---|
| Knowledge Base | Must | 🟡 (see AI-FR-02) |
| Doubt Solver | Must | 🟡 Tutor answers grounded doubts; missing: image/document/audio inputs, **hidden during live exams**, doubt→FAQ |
| Notes Generator | Must | ❌ |
| Test Generator (question drafts) | Must | ❌ |
| Usage controls | Must | 🟡 (see AI-FR-06; voice + message limits done in v0.7) |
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
