# 09 · Safety and governance

| Risk | Control in the prototype | Production addition |
|---|---|---|
| Cross-tenant data leak | `tenant_id` in every query; 404 for other tenants; tests | PostgreSQL RLS, pen test |
| Student reads another student's data | `require_self_or_staff`, sessions/conversations bound to user | Same + audit log |
| Unauthorised callers | `X-Service-Key` (backend only) | mTLS or signed JWT between services |
| Hallucinated facts | Grounding check, citations validated, "not in your notes" behaviour | Golden-set evals in CI, quality dashboard |
| Wrong corrections in memory | Rules tuned for precision + LLM output validated against the learner's words | Teacher review of disputed corrections |
| Prompt injection (student or uploaded file) | Sources wrapped as data; injection phrases flagged; no tools/actions | Moderation model, red-team set |
| Student in distress | Wellbeing detection → supportive reply with helpline (Tele-MANAS 14416) + teacher escalation | Policy per tenant/country |
| Homework cheating | Socratic hint ladder in the prompt; teacher instructions | Detect pasted assignment questions from the LMS |
| Official-score confusion | All scores labelled "indicative practice" | Same |
| AI cost blow-up | Daily message quota, usage metering, local models | Per-tenant budgets, alerts |
| Minors' data | No data used for model training; local models by default | Guardian consent, age-aware policies (DPDP Act) |

**Principles:** the AI assists and never makes academic, admission or visa decisions. Teachers can see and correct what
the AI records. Students are told they are talking to an AI.
