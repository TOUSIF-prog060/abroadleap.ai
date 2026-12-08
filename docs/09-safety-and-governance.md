# 09 · Safety and governance

| Risk | Control in the prototype | Production addition |
|---|---|---|
| Cross-tenant data leak | `tenant_id` in every query; 404 for other tenants; tests | PostgreSQL RLS, pen test |
| Student reads another student's data | `require_self_or_staff`, sessions/conversations bound to user | Same + audit log |
| Unauthorised callers | `X-Service-Key` (backend only) | mTLS or signed JWT between services |
| Hallucinated facts | Grounding check, citations validated, "not in your notes" behaviour | Golden-set evals in CI, quality dashboard |
| Wrong corrections in memory | Rules tuned for precision + LLM output validated against the learner's words | Teacher review of disputed corrections |
| Prompt injection (student or uploaded file) | Sources wrapped as data; injection phrases flagged (chat and voice, incl. every recognition alternative and the free-talk topic); no tools/actions; `clean_output` on every reply and every spoken sentence | Moderation model, red-team set |
| Student in distress | Wellbeing detection → supportive reply with helpline (Tele-MANAS 14416) + teacher escalation. **Voice has the same checks as chat** (v0.7): the roleplay stops, the reply is in English, the session pauses and a human gets the last 5 turns; `ai.safety.escalated` | Policy per tenant/country, event relay to on-call staff |
| Homework cheating | Socratic hint ladder in the prompt; teacher instructions | Detect pasted assignment questions from the LMS |
| Official-score confusion | All scores labelled "indicative practice" | Same |
| AI cost blow-up | One daily counter for chat + voice, voice minutes per student/day and per tenant/month (server clock), soft/hard limits, admin notifications, input length caps | Token/cost budgets per tenant |
| Minors' data | No data used for model training; local models by default; voice consent required before any voice session, guardian-only per tenant (v0.7); audio is not stored | Verified guardian (Parent role + age from the LMS), age-aware policies (DPDP Act) |

**Principles:** the AI assists and never makes academic, admission or visa decisions. Teachers can see and correct what
the AI records. Students are told they are talking to an AI.

**Voice and chat share one safety path (v0.7).** `safety.check_input` screens the transcript and every recognition
alternative (a crisis word may be in the second hearing only), `tutor.engine.escalate` creates the hand-over for both
channels, and `clean_output` runs on every sentence before it is spoken. Tests: `tests/test_v07_voice_safety.py`.
