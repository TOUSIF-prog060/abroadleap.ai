# 00 · Project charter: LeapTutor AI

## Context
AbroadLeap One / LeapOS is an education platform (LMS + CRM + operations) in the same category as Physics Wallah's or
Byju's learner portals and Coursera's course platform: institutes manage students, courses, batches, tests and fees.
The product has **four parts**: a web application, two mobile applications (student and staff), and the AI layer.

Typical LMS platforms already offer courses, videos, tests and chatbots. **The AI tutor is our edge.**

## Goal of this project
Design and build the **AI tutor layer** as an independent, integratable service, and deliver a **working prototype** the
client can use live.

## Scope

| In scope (AI team) | Out of scope (other teams) |
|---|---|
| Tutor conversation engine (text, streaming) | Login, users, roles, passwords |
| Course-material ingestion, search and citations (RAG) | Course/batch/enrolment management |
| Learner Memory: error tracking, mastery, personal drills | Payments, CRM, admissions |
| Speaking Room: voice roleplay engine, reports, pronunciation practice | Production mobile/web UI |
| AI safety, escalation to teachers, usage metering | Hosting of the main platform |
| API contract + demo UI to show the client | |

## Prototype constraints (agreed)
* **AI model: ChatGPT via the OpenAI API** (decision v0.3, ADR-007). Without a key it runs in deterministic offline mode.
* First language pack: **German A1–B1** for Indian learners (GermanLeap pilot). Architecture is language-agnostic.
* Voice uses the browser's built-in speech recognition and synthesis (free); a server-side voice stack is a production upgrade.

## Success criteria for the prototype demo
1. A student can chat with a course tutor and get answers **cited from the teacher's material**.
2. A mistake in chat **or** in a voice conversation appears in the student's Learner Memory within the same turn.
3. The student gets drills built from **their own past sentences**, and mastery visibly changes.
4. A teacher can upload material, test retrieval, see class-wide weak patterns and answer escalated questions.
5. Works with an OpenAI key in one `.env` line; still runs (offline mode) without one.
6. All 59 automated tests pass (tenant isolation, permissions, grounding, memory, speaking, safety).
