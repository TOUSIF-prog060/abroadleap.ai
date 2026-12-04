---
name: abroadleap-ai-requirements
description: Client AI requirements for AbroadLeap One / LeapOS (LeapTutor AI). Use before designing, building, reviewing or integrating any AI feature so work stays inside client scope.
---

# AbroadLeap One / LeapOS: client AI requirements (source of truth)

Distilled from the five client documents (Dec 2026). Use it to keep every AI change inside what the client asked for.

## How to use this skill (do this every time)
1. **Before building:** find the requirement ID / service below that the task serves. No match → do not build it; tell
   the user it is outside client scope and ask. Never add "nice" features silently.
2. **Respect priority and tier:** the client ranks AI as **Priority 4 (P4)** of the platform. Inside AI, build
   **Must (first AI release)** before **Advanced**, and **Advanced** before **Future** (section 4).
3. **Check the red lines (section 9) and acceptance criteria (section 6)** on every change; write tests named after the
   acceptance IDs (e.g. `test_AI_AC_03_...`).
4. **Use the client's names**: API paths, entities, permissions and events in sections 7–8, so integration is drop-in.
5. **Conflicts / unclear points (section 11):** do not decide silently; list them for the client.
6. When reporting, cite IDs ("implements AI-FR-03, AI-AC-01/02").

## 1. Source documents and precedence
| # | Document | Role |
|---|---|---|
| 1 | **AbroadLeap One Master Product & Developer Blueprint** (58 pp) | **Authoritative build spec** (Sections 7–20 are the spec; "must/should/may"; IDs like AI-FR-01). Wins on conflict. |
| 2 | AbroadLeap One Phase 1 Developer Requirements (13 pp) | Detailed AI feature behaviour (sections 8.1–8.7) |
| 3 | AbroadLeap One Advanced LMS Feature Specification (10 pp) | AI suite list (section 8) + governance |
| 4 | LeapOS AI Complete Product Blueprint (30 pp) | Later multi-tenant SaaS product: AI governance, rollout, safety |
| 5 | LeapOS AI Document 02 Feature Breakdown (23 pp) | Module 01 AI Command Centre, Module 07 AI Learning Ecosystem: screens, entities, events, acceptance |
Docs 1–3 = AbroadLeap One (the client's own institutes). Docs 4–5 = LeapOS (the SaaS product built on it later). Use
4–5 for detail only where it agrees with 1–3.

## 2. Platform context the AI must fit
* **Org model:** Platform → **Tenant** (hard data wall) → **Brand** → **Branch** → Course → Batch → Enrolment.
  Enrolment is the only source of access.
* **Launch brands (one tenant: AbroadLeap Global Pvt. Ltd.):** **GermanLeap** (German, Goethe/telc, CEFR, nursing and
  Ausbildung pathways), **AbroadLeap Study** (IELTS, PTE, GRE, GMAT, SAT, English speaking, study abroad),
  **AcadLeap** (CLAT, AILET, CUET, IPMAT: **under-18 learners**, parental consent).
* **Stack decided by the client:** web **Next.js/React/TS**; backend **NestJS modular monolith**; mobile **Flutter**
  (one codebase, Android + iOS); **PostgreSQL with tenant_id + Row-Level Security**; **pgvector** for vectors;
  managed queue; **AI = a separate service** (Phase 1 doc: Python/FastAPI acceptable) with RAG, model routing and
  usage metering, "one brain for all brands and modules, not separate chatbots".
* Modules: M1 LMS (P1), M2 Test Portal (P2), **M3 AI Brain (P4)**, M4 CRM (P3), M5 ERP (P3), M6 Marketing (P3),
  M7 Video (P1), M8 SaaS Control Centre (P1 base / P5).
* Shared core services (identity, tenancy, files, notifications, payments, events, audit, search, settings, feature
  flags) must be used; no module builds its own login, file store or message sender.
* Domain events: `lesson.completed`, `attempt.submitted`, `result.published`, `usage.threshold_reached` (modules react
  to events). Entitlements API: soft limit warns, hard limit blocks new usage only; AI usage is a metered counter.
* Language: English UI at launch, German and Hindi later; all text translatable. Timezone Asia/Kolkata, INR.
* Principle 6: **"AI assists, humans decide."** Principle 3: tenant safety before features.

## 3. The 14 AI services (Master Blueprint 7.3)
| Service | Does | Inputs | Guardrail / human role |
|---|---|---|---|
| Personal Tutor | Explains, asks questions, adapts level | Course, level, history | Cites lesson sources; says when unsure |
| Voice Tutor | Spoken practice, pronunciation hints | Audio, level, scenario | **Consent**; feedback is guidance, not certification |
| Doubt Solver | Answers from a lesson or test | Question, lesson context | Escalates on low confidence; **hidden during live exams** |
| Interviewer | Mock interviews (nursing, Ausbildung, university, visa-style) | Role, profile, rubric | No outcome promise; recording consent |
| Counsellor | Suggests courses / next steps | Goals, background, catalogue | No visa/job/admission guarantees; hand over to human |
| Course Creator | Drafts outlines and lessons | Syllabus, source files | Teacher approval before publish |
| Notes Generator | Summaries, revision notes | Lesson transcript, PDF | Linked to source; editable |
| Test Generator | Drafts questions + answers + explanations | Topic, level, type | **Mandatory reviewer approval; duplicate check** |
| Answer Evaluator | Rubric draft score for writing/speaking | Response, rubric | Calibrated vs teacher scores; override always |
| Learning Path Generator | Weekly plan from goal, exam date, gaps | Skill map, availability | Student and mentor can edit |
| Performance Analyst | Strengths, weaknesses, risk | Results, activity | Shows evidence behind each statement |
| Class Summarizer | Summary, key points, homework from recordings | Transcript | Teacher reviews before release |
| Knowledge Base | Approved content store for all services | Docs, FAQs, policies | Owner, version, expiry |
| Admin Copilot | Business questions, drafts messages | Permitted reports via tools | **Read-only by default**; actions need confirmation |

Also required (Phase 1 / LMS spec): **AI Language Coach** (DE vocab, grammar correction, sentence building, CEFR practice,
personalised revision), **AI IELTS/English Coach** (band estimates labelled indicative), **AI Search** (semantic,
access-aware), **AI Content Assistant** (outlines, worksheets, quizzes, vocab lists, announcements, FAQs, social drafts),
**AI sales / support assistants** (lead summaries, follow-up drafts, policy Q&A), **AI Performance Insights**.

## 4. Scope tiers and order (what to build when)
* **Must, first AI release (Master 7.3):** Knowledge Base, Doubt Solver, Notes Generator, Question drafts (Test
  Generator), **usage controls**.
* **Advanced:** tutor with memory, writing evaluator, learning paths, counsellor, admin copilot; AI-FR-09 (all 14
  configurable per brand), AI-FR-10 (voice tutor and speaking practice).
* **Future:** real-time voice tutor, speaking scoring, interviewer with scenarios; adaptive testing; AI evaluation at
  scale; CRM AI priority, call summaries; marketing AI copy drafts.
* P4 exit gate: evaluation thresholds met per service; safety review; usage limits working.
* LeapOS rollout (agrees): Initial = writing assistant for teachers/counsellors, grounded Q&A, quiz/worksheet generation
  with review → Next = personal tutor, adaptive practice, error notebook, mastery, helpdesk suggestions → Advanced =
  realtime voice, speaking feedback, custom tutor builder, multi-agent with strict tool permissions.
* Built from the start (16.7): question model shared by quizzes and AI; skill and level tags on content; consent
  records; entitlements and usage counters; event outbox.

## 5. Functional requirements (IDs)
| ID | The system must provide | Level |
|---|---|---|
| AI-FR-01 | Single AI gateway used by all modules | Must |
| AI-FR-02 | Knowledge base with **ownership, versioning, expiry and brand scope** | Must |
| AI-FR-03 | Answers cite sources and admit when no source exists | Must |
| AI-FR-04 | Learner context assembled with **data minimisation** | Must |
| AI-FR-05 | Provider adapters, routing, fallback and **prompt versions** | Must |
| AI-FR-06 | **Per-tenant and per-user** usage limits and dashboards | Must |
| AI-FR-07 | Generated content stays **draft until a human approves** | Must |
| AI-FR-08 | Handover to teacher or counsellor **with context** | Must |
| AI-FR-09 | All fourteen services configurable **per brand** | Advanced |
| AI-FR-10 | Voice tutor and speaking practice | Advanced |
| TST-FR-10 | Rubric evaluation for writing and speaking with second review (Test Portal, P2) | Must |
| TST-FR-13 | AI question drafting and answer evaluation with human override | Advanced, P4 |
| CRM-FR-09 | Rule-based lead scoring, later AI priority **with reasons** | Advanced, P3–P4 |

Detailed behaviour (Phase 1 doc 8.x):
* **Language Tutor (8.1):** German, French, Spanish, Japanese, Italian, English (more configurable later); level-aware
  (beginner→advanced, course level and objectives); grammar explanations, vocab practice, sentence correction,
  translation support, guided exercises; roleplays: introductions, shopping, travel, workplace, interviews, Ausbildung,
  everyday; **explain the mistake and encourage another try, don't just give the answer**. Explain German in English or
  **Hindi** (Master).
* **Voice and Speaking Partner (8.2):** STT + TTS; configurable **duration, topic, difficulty and roleplay**; feedback
  on pronunciation, fluency, grammar, vocabulary, sentence structure (where the speech tech supports it); show
  **transcript, corrections, suggested improved answer and practice history**; meter **voice minutes**.
* **Writing Evaluator (8.3):** configurable rubrics; highlight grammar, spelling, vocabulary, word order, coherence,
  task completion; corrections + explanations + improved version; trainer review/override; label "indicative AI feedback".
* **Doubt Solver / Course Assistant (8.4):** answers from approved course content, PDFs, notes, lesson transcripts;
  prefer the student's course/level; show source refs; if not confident say so and **route to trainer/support**;
  inputs may include **text, image or document/audio** (LMS spec); resolved doubts can become FAQs after moderation.
* **Study Planner / Progress Coach (8.5):** plan from course, level, **target date, available study time**, assessment
  results; recommend revision by weak skills; reminders subject to notification preferences; student and trainer can
  edit/approve. Skill map for German: **Hören, Lesen, Schreiben, Sprechen by CEFR level**.
* **Staff assistants (8.6):** content, counsellor, sales, support assistants; humans review consequential decisions.
* **Administration and governance (8.7):** central config of providers/models, prompts, feature availability, limits;
  track **requests, tokens, voice minutes, errors, estimated cost by user, feature and division (brand)**; daily/monthly
  limits, rate limits, alerts, admin overrides; model fallback; prompt-injection/data-leak protection; **admin controls
  for retention, deletion and access to AI conversation history**.
* **AI quality dashboard (LMS spec):** feedback buttons, answer-quality sampling, hallucination reports, latency and cost
  per tenant/course.
* LeapOS Module 07 screens: AI Tutor Studio, Practice Arena (speaking, listening, reading, writing, grammar, vocab,
  roleplay, adaptive drills), Teacher Studio (lesson plans, notes, worksheets, quizzes, flashcards, mock tests,
  feedback), Student Learning Profile (**mastery map, error notebook, streaks, spaced repetition, next activity**), AI
  Assessment Review (rubric, evidence, suggested score, override). Module 01: AI Command Centre, Business Copilot,
  **Action Review Queue**, AI Activity & Usage, Knowledge Sources.

## 6. Acceptance criteria (must pass, write a test for each)
* **AI-AC-01** Question covered by approved content → answer cites that source.
* **AI-AC-02** No source → assistant says so **and offers handover**.
* **AI-AC-03** Brand A user → no content from another tenant or unpermitted brand, **including under prompt-injection tests**.
* **AI-AC-04** Generated questions → **none visible to students before approval**.
* **AI-AC-05** Limit reached → further calls stop gracefully **and the admin is notified**.
* **AI-AC-06** Evaluator release → agreement with teacher scores meets the academic owner's threshold.
* SAAS-AC-01: every endpoint, file, search, cache, report **and AI query** refuses other-tenant data.
* LeapOS 07: tutor distinguishes sourced content from unsupported inference; teachers preview/edit/approve generated
  content; AI scoring shows rubric evidence + override with audit; mastery changes only by documented scoring rules;
  voice/AI usage metered to correct tenant/user, quotas and consent enforced.
* LeapOS 01: no retrieval outside user's org/branch/record permissions; action proposals show targets and need
  confirmation; every request logs model/provider, tokens or minutes, estimated cost, tenant, outcome; admins set
  limits and inspect failed/blocked/escalated activity.

## 7. Architecture rules (Master 15, LeapOS 12)
* **Request flow:** Request → authentication and **entitlement** → safety input check → build learner context →
  retrieve approved content (**tenant and brand filter**) → choose model → generate → **validate output and citations**
  → respond → log usage and feedback → human handover if needed.
* **RAG:** ingest with **owner, brand, course, level, language, rights status, expiry**; split along headings and
  exercises; embed; filter by **tenant, brand, enrolment and level BEFORE similarity search**; hybrid keyword + vector;
  **re-rank**; cite; re-index on change; remove expired; **review unanswered questions**. Start with **pgvector**.
* **Model routing by task:** classification/tagging/simple FAQ → small fast model; tutoring → strong model; writing
  evaluation → strong model + rubric + structured output; embeddings tested on German, English and Hindi; speech →
  specialised STT/TTS (test Indian-accented German and English on ordinary phones). **Model names are configuration,
  never hard-coded.** Gateway: adapters, timeouts, retries, fallback, prompt versioning, structured-output validation,
  per-tenant budgets.
* **Voice pipeline:** mic → streaming connection → VAD → STT → tutor orchestration → TTS → playback **with interruption**.
  Pronunciation scoring needs a specialised service validated against teachers.
* **Learner context (minimised):** brand and course; CEFR/exam level; target exam and date; goals and career pathway;
  lesson progress; recent test results by skill; **common error types**; preferred language; **consented**
  conversation memory. Only fields needed for the task go to the model. **Never send fees, identity documents or
  counsellor private notes to the tutor.**
* **Memory:** conversation (recent turns + summary; session or configured period); learner profile (goal, level, skill
  gaps, preferences; while enrolled, **editable**); knowledge (until expired). **Never stored:** identity documents,
  payment data, sensitive personal disclosures.
* **Gateway API design:** modules call with **service name, actor, context references and input**; the gateway builds
  context itself (a module cannot send another tenant's data); **long jobs return job IDs**.
* **Admin per brand:** services on/off, tone, languages, sources, banned topics, limits, **handover hours and queue**.
  Dashboards: requests, latency, tokens, failures, ratings, escalations, **unanswered topics**. Handover creates a
  **ticket with transcript summary and context**.
* **Non-functional:** first text token **≤ ~3 s** typical; voice round trip conversational (validate in prototype);
  **every AI call logged with model, version, tokens and tenant**; fallback when provider is down.

## 8. Names to use (for drop-in integration)
* **APIs:** `/ai/chat` (streaming) · `/ai/voice/sessions` · `/ai/generate/{notes|questions|outline|summary}` (async
  jobs) · `/ai/evaluate` · `/ai/learning-path` · `/ai/knowledge` · `/ai/settings` · `/ai/usage` · `/ai/feedback` · `/ai/handover`
* **Permissions:** `ai.use`, `ai.generate_content`, `ai.approve_content`, `ai.manage_knowledge`, `ai.configure`, `ai.view_transcripts`
* **Entities (Master):** knowledge_source 1-N document 1-N chunk (embedding); ai_profile (per brand and service);
  conversation 1-N message 0-N citation; learner_memory; prompt_version; ai_usage_event; ai_feedback; handover_ticket;
  evaluation_run. (LeapOS adds TutorProfile, TutorInstructionVersion, PracticeSession, PracticeItem, LearnerMastery,
  ErrorNotebookItem, SpacedRepetitionSchedule, GeneratedResource, AIGradingSuggestion, TeacherReview, VoiceSession,
  AIActionProposal, AIActionExecution, SafetyReview.)
* **Events:** `ai.session.created`, `ai.response.completed`, `ai.action.proposed|approved|rejected`,
  `ai.usage.threshold_reached`, `knowledge.source.synced`, `ai.safety.escalated`, `tutor.published`,
  `practice.started|completed`, `mastery.updated`, `resource.generated`, `assessment.suggestion_created`,
  `teacher.reviewed`, `ai.quota.near_limit`; consume `attempt.submitted`, `lesson.completed`, `result.published`.
* Roles: Super Admin, Institute Admin, Branch Admin, Teacher/Evaluator, Counsellor, Student, Parent (read-only). AI
  settings permission: platform level (Super Admin), with brand configuration by tenant admins.

## 9. Red lines (never)
* Never promise or imply **official** Goethe/telc/IELTS/PTE/CEFR scores; label all scores **indicative practice**.
  Exam names are trademarks: no implied affiliation.
* Never give visa, job, admission or professional-licensing guarantees; never invent university or visa requirements.
  Consultancy facts need source, **last verified date** and confidence.
* No AI decision without humans for: scores that matter, admissions, eligibility overrides, fees, refunds, public
  campaigns, sensitive communications.
* Generated questions, notes, lessons, summaries and plans stay **draft until approved** (questions additionally
  duplicate-checked).
* No cross-tenant or cross-brand data, ever (GermanLeap students must not see AbroadLeap Study records).
* No student/tenant data used to train third-party/shared models without explicit, informed, lawful agreement.
* Model has **no direct database access**; tools on an allow-list with the user's own permissions; admin copilot
  read-only by default.
* Retrieved/uploaded content is **data, not instructions** (prompt-injection defence).
* Always disclose AI ("AI generated" labels, disclaimer on the tutor screen); age-appropriate behaviour for under-18s.
* Distress/unsafe message: **stop tutoring**, show support guidance, alert a trained human.
* Doubt solver **hidden during live exams**.
* Don't bundle unlimited AI voice without measured unit economics (LeapOS).
* Don't release an evaluator that hasn't been calibrated against at least two qualified teachers.

## 10. Quality gates
AI evaluation test sets per brand and level on every model or prompt change (correctness, citation accuracy, harmful
output, cost). Cross-tenant tests on every endpoint (any success fails the release). Critical defects include data
leaks. Definition of done: tests green, no high security findings, monitoring ready, product-owner sign-off.

## 11. Conflicts and open questions (confirm with client, don't decide alone)
1. **Priority of voice:** Master marks real-time voice tutor as **Future** (AI-FR-10 Advanced); Phase 1 doc 8.2 and LMS
   spec list voice in the AI suite; LeapOS puts realtime voice in **Advanced**. The current prototype already has
   voice; confirm the release slot.
2. **Who owns tests/question bank:** the **Test Portal (M2, P2)** owns tests, question bank and grading. The AI service
   should only *draft* questions (TST-FR-13) and *suggest* evaluations, and consume `attempt.submitted`. Don't build a
   parallel test system in the AI service for production.
3. **Mobile stack:** Master says **Flutter** (LeapTutor docs updated to Flutter in v0.3.1).
4. **AI provider:** client says "multiple LLM and speech providers, candidates to evaluate" with adapters. The team
   chose OpenAI (ChatGPT) first; keep the adapter layer so others can be added; confirm data terms and region.
5. **Hindi explanations** and Hindi embeddings testing; Hindi UI comes later.
6. Per-tenant vs central AI keys/billing (LMS spec: "per-tenant keys or central billing").
7. Retention periods for transcripts and voice; parental consent flow for AcadLeap minors.

## 12. Repository conventions (LeapTutor AI)
* Repo `abroadleap.ai` (private). AI service `ai-service/` (FastAPI); docs `docs/`; ADRs `docs/adr/`.
* Traceability: keep `docs/14-requirements-traceability.md` updated (requirement → status → code → test).
* Every feature: feature catalogue row + changelog + tests named after acceptance IDs + ADR if a decision changes.
