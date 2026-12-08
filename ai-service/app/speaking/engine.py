"""Speaking Room engine: voice roleplay turns + session report + pronunciation check.

Audio never reaches this service in the prototype: the browser (or mobile app) does speech-to-text and
text-to-speech, and sends the transcript + recognition confidence. This keeps the AI layer free and
provider-independent. Production upgrade path (server-side STT/TTS, LiveKit) is in docs/07-speaking-room.md."""
from __future__ import annotations

import re
import time
from typing import Any, AsyncIterator

from fastapi import HTTPException

from .. import consent, db, usage
from ..knowledge import retriever
from ..memory import extractor, store
from ..providers.llm import LLMRequest, StreamStats, get_llm, stream_llm
from ..safety import SafetyResult, check_input, clean_output
from ..security import Identity
from ..tutor.engine import escalate, load_tutor
from ..tutor.prompts import format_sources
from . import offline_teacher, pronounce, roleplay, teacher, understand
from . import report as speaking_report
from .scenarios import SCENARIOS, Scenario

# Static part first, per-turn part last: OpenAI caches a repeated prompt prefix, which cuts time-to-first-word.
SPEAK_SYSTEM = """You are {persona} Scene: {setting}
You are talking with a {level} learner of German in a SPOKEN roleplay. Everything you write is read aloud.

How you speak
- ONLY German. Max 2 short sentences, simple words for {level}. No lists, emojis, brackets or markdown.
- Stay in character. React to what the learner actually said before moving on. End with something they can answer.
- Correction style: RECAST. Repeat their idea correctly inside your natural reply; never say "falsch" or "wrong".
- Their words come from speech recognition: no punctuation, sometimes a wrong or missing word. Guess the most likely
  meaning from the scene. A sentence that starts with a W-word or a verb is usually a question: answer it.
- If they use English, are stuck, or ask you to repeat: answer slowly in very simple German and offer one short
  sentence they could say.
- Lead the scene toward the open goals one at a time, naturally. Never read the goals out.

This turn
- What the learner meant: {signals}
- Verified grammar slips in their last sentence: {detected}
- Open goals: {open_goals}
- {next_hint}
- Learner memory (weak points to gently practise): {memory}"""


def _scenario(scenario_id: str) -> Scenario:
    sc = SCENARIOS.get(scenario_id)
    if not sc:
        raise HTTPException(404, "Scenario not found")
    return sc


def _limit_error(lim: usage.LimitReached, report: dict[str, Any] | None = None) -> HTTPException:
    detail: dict[str, Any] = {"code": "usage_limit", "metric": lim.check.metric, "message": lim.message}
    if report is not None:
        detail["report"] = report
    return HTTPException(429, detail)


MAX_DURATION_MIN = 30   # scenarios only have a typical length (`minutes`), no maximum of their own yet


def _session_settings(identity: Identity, sc: Scenario, duration_min: int | None, difficulty: str | None,
                      topic: str | None) -> dict[str, Any]:
    """Phase 1 doc 8.2: configurable duration, topic and difficulty."""
    if topic is not None:
        topic = topic.strip()
        if sc.id != "free_talk":
            raise HTTPException(422, "A topic can only be chosen for free conversation (free_talk).")
        safety = check_input(topic)
        if safety.escalate:  # a distress phrase typed as the topic still reaches a human
            escalate(identity, "safety", topic, channel="voice")
        if not safety.allowed or safety.note:
            raise HTTPException(422, {"code": "topic_rejected", "message": safety.reply if not safety.allowed else
                                      "Please choose a different topic, for example 'my weekend' or 'food'."})
    return {"duration_min": min(duration_min, MAX_DURATION_MIN) if duration_min else None,
            "difficulty": difficulty or sc.level, "topic": topic or None}


def _level(s: dict[str, Any], sc: Scenario) -> str:
    return ((db.loads(s.get("state"), {}) or {}).get("settings") or {}).get("difficulty") or sc.level


def start_session(identity: Identity, scenario_id: str, tutor_id: str | None = None, duration_min: int | None = None,
                  difficulty: str | None = None, topic: str | None = None) -> dict[str, Any]:
    sc = _scenario(scenario_id)
    consent.require_voice(identity)  # 403 consent_required (guardian-only tenants: a guardian's consent)
    try:
        usage.enforce(identity, voice=True)
    except usage.LimitReached as lim:
        raise _limit_error(lim) from None
    settings_ = _session_settings(identity, sc, duration_min, difficulty, topic)
    session_id = db.new_id("spk")
    goals = {g.id: False for g in sc.goals}
    state: dict[str, Any] = {"settings": settings_}
    if sc.mode == "teacher":
        if tutor_id:
            load_tutor(identity, tutor_id)  # tenant-scoped: 404 / 403 if the student can't use these books
        state.update({"tutor_id": tutor_id, "target": None, "attempts": 0, "learned": [], "review": []})
    db.execute(
        "INSERT INTO speaking_sessions (id,tenant_id,student_id,scenario_id,goals_state,state,started_at) "
        "VALUES (?,?,?,?,?,?,?)",
        (session_id, identity.tenant_id, identity.user_id, scenario_id, db.dumps(goals), db.dumps(state), db.now()),
    )
    opening = sc.opening
    past = [p for p in store.recent_sessions(identity.tenant_id, identity.user_id, 3) if p["kind"] == "speaking"]
    if past and sc.id == "free_talk":
        opening = "Hallo, schön, dich wiederzusehen! Wie geht's dir heute?"
    _add_turn(identity, session_id, "ai", opening, None)
    return {"session_id": session_id, "scenario": sc.public(), "ai_text": opening, "goals": goals,
            "returning": bool(past), "settings": settings_}


def _add_turn(identity: Identity, session_id: str, speaker: str, text: str, confidence: float | None,
              meta: dict[str, Any] | None = None) -> str:
    """`meta` keeps the real per-turn measurements the report is built from (speaking time, response time,
    English/German share, goals reached, help requests, pronunciation result)."""
    turn_id = db.new_id("trn")
    db.execute(
        "INSERT INTO speaking_turns (id,tenant_id,session_id,speaker,text,confidence,meta,created_at) "
        "VALUES (?,?,?,?,?,?,?,?)",
        (turn_id, identity.tenant_id, session_id, speaker, text, confidence, db.dumps(meta or {}), db.now()),
    )
    return turn_id


def _timing(t: dict[str, Any] | None) -> dict[str, int]:
    """Client-measured timing (voice detector): how long they spoke, how long they took to start."""
    out = {}
    for k in ("speech_ms", "wait_ms"):
        v = (t or {}).get(k)
        if isinstance(v, (int, float)) and 0 <= v <= 120_000:
            out[k] = int(v)
    return out


def _load_session(identity: Identity, session_id: str) -> dict[str, Any]:
    s = db.query_one("SELECT * FROM speaking_sessions WHERE id=? AND tenant_id=? AND student_id=?",
                     (session_id, identity.tenant_id, identity.user_id))
    if not s:
        raise HTTPException(404, "Session not found")
    return s


def _for_speech(text: str) -> str:
    text = re.sub(r"[*_#`>\[\]()]", "", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text


_SENTENCE_END = re.compile(r"([.!?…]+)(\s+|$)")


def _pop_sentences(buf: str, final: bool = False, keep_tags: bool = False) -> tuple[list[str], str]:
    """Split streamed text into speakable sentences as early as possible.
    A sentence is released at . ! ? (or at a comma once it is long), so text-to-speech can start
    on sentence 1 while the model is still writing sentence 2. Never cuts inside a <de>/<practice> tag
    (teacher mode), so "<de>Guten Tag! Wie geht's?</de>" stays one German phrase."""
    clean = teacher.clean_markup if keep_tags else _for_speech
    out: list[str] = []
    while True:
        cut = None
        for m in _SENTENCE_END.finditer(buf):
            if m.end() >= 6 and not teacher.unbalanced(buf[:m.end()]):
                cut = m.end()
                break
        if cut is None and len(buf) > 90 and "," in buf[40:]:
            i = buf.index(",", 40) + 1
            if not teacher.unbalanced(buf[:i]):
                cut = i
        if cut is None:
            break
        out.append(buf[:cut].strip())
        buf = buf[cut:]
    if final and buf.strip():
        out.append(buf.strip())
        buf = ""
    # clean_output first (the safety layer's scaffolding filter needs the tags intact), then the speech clean-up
    return [y for y in (clean(clean_output(x)) for x in out) if y], buf


def screen(text: str, alternatives: list[str] | None = None) -> SafetyResult:
    """The text tutor's safety check, run on the transcript AND every recognition alternative: a crisis
    phrase the recogniser only offered as a second hearing still counts."""
    main = check_input(text)
    alts = [check_input(a) for a in (alternatives or []) if a and a.strip() and a != text]
    hit = next((r for r in [main, *alts] if r.escalate), None)
    if hit:
        return hit
    if not main.allowed:
        return main
    return SafetyResult(True, note=next((r.note for r in [main, *alts] if r.note), ""))


async def _safety_stream(
    identity: Identity, s: dict[str, Any], text: str, confidence: float | None,
    alternatives: list[str] | None, safety: SafetyResult, timing: dict[str, Any] | None, t0: float,
) -> AsyncIterator[dict[str, Any]]:
    """No tutoring this turn. Distress: pause the session (no more turns), hand over to a human with the
    last turns as context, and answer in English whatever the roleplay language is."""
    session_id = s["id"]
    if safety.escalate:
        turn_id = _add_turn(identity, session_id, "learner", text, confidence,
                            {**_timing(timing), "safety": safety.reason})
        db.execute("UPDATE speaking_sessions SET status='paused_safety' WHERE id=?", (session_id,))
        said = next((h for h in [text, *(alternatives or [])] if check_input(h).escalate), text)
        last = db.query("SELECT speaker, text, created_at FROM speaking_turns WHERE session_id=? "
                        "ORDER BY created_at DESC, rowid DESC LIMIT 5", (session_id,))
        escalate(identity, "safety", said, channel="voice", speaking_session_id=session_id, message_id=turn_id,
                 context=[{"role": t["speaker"], "text": t["text"]} for t in reversed(last)])
        _add_turn(identity, session_id, "ai", safety.reply, None, {"safety": safety.reason})
    yield {"event": "sentence", "text": safety.reply, "lang": "en-US"}
    if safety.escalate:
        yield {"event": "safety", "reason": safety.reason, "escalated": True, "message": safety.reply}
    yield {"event": "done", "ai_text": safety.reply, "provider": "safety", "model": None, "practice": None,
           "first_sentence_ms": None, "total_ms": round((time.perf_counter() - t0) * 1000, 1),
           "session_paused": safety.escalate}


TIME_UP_TEACHER = "That's our time for today. You did really well! Here is your report."


async def _time_up_stream(identity: Identity, s: dict[str, Any], sc: Scenario, text: str, confidence: float | None,
                          timing: dict[str, Any] | None, t0: float) -> AsyncIterator[dict[str, Any]]:
    _add_turn(identity, s["id"], "learner", text, confidence, {**_timing(timing), "words": len(text.split())})
    closing = TIME_UP_TEACHER if sc.mode == "teacher" else teacher.clean_markup(sc.closing)
    _add_turn(identity, s["id"], "ai", closing, None, {"time_up": True})
    yield {"event": "sentence", "text": closing}
    report = end_session(identity, s["id"])
    yield {"event": "done", "ai_text": closing, "provider": "session", "model": None, "practice": None,
           "first_sentence_ms": None, "total_ms": round((time.perf_counter() - t0) * 1000, 1),
           "session_ended": True, "reason": "duration", "report": report}


async def learner_turn_stream(
    identity: Identity, session_id: str, text: str, confidence: float | None, interrupted: bool = False,
    alternatives: list[str] | None = None, timing: dict[str, Any] | None = None,
) -> AsyncIterator[dict[str, Any]]:
    """One spoken turn, streamed.
    Events: `feedback` (instant: corrections + goals, before the model starts),
            `sentence` (each speakable sentence as soon as it is complete), `done`."""
    t0 = time.perf_counter()
    s = _load_session(identity, session_id)
    if s["status"] == "paused_safety":
        raise HTTPException(409, "This session was paused for your safety. Your teacher has been told.")
    if s["status"] != "live":
        raise HTTPException(409, "Session already ended")
    sc = _scenario(s["scenario_id"])
    # safety first (red line: distress -> stop tutoring, support guidance, alert a human), before any
    # pronunciation check, roleplay logic or model call. Every recognition alternative is screened too.
    safety = screen(text, alternatives)
    if not safety.allowed:
        async for ev in _safety_stream(identity, s, text, confidence, alternatives, safety, timing, t0):
            yield ev
        return
    # usage: bill voice time on the server clock, then the shared limits. Hard limit: end gracefully with the report.
    usage.meter_voice(identity, s, "speaking.teacher" if sc.mode == "teacher" else "speaking.turn",
                      _timing(timing).get("speech_ms"))
    try:
        usage_warning = usage.enforce(identity, voice=True, metered_turn=True)
    except usage.LimitReached as lim:
        raise _limit_error(lim, end_session(identity, session_id)) from None
    # chosen duration has passed: this turn closes the scene and the session ends with its report
    duration = ((db.loads(s.get("state"), {}) or {}).get("settings") or {}).get("duration_min")
    if duration and db.now() - s["started_at"] >= duration * 60:
        async for ev in _time_up_stream(identity, s, sc, text, confidence, timing, t0):
            yield ev
        return
    if sc.mode == "teacher":
        async for ev in _teacher_turn_stream(identity, s, sc, text, confidence, interrupted, t0, alternatives, timing,
                                             safety.note, usage_warning):
            yield ev
        return
    goals: dict[str, bool] = db.loads(s["goals_state"], {})
    state: dict[str, Any] = db.loads(s.get("state"), {}) or {}

    # understanding: best of the recognition alternatives, goals, grammar slips, intent (question/English/repeat...)
    u = roleplay.understand(sc, goals, text, alternatives)
    meta = {**_timing(timing), "german_share": round(u.german_share, 2), "english": u.english,
            "help": u.repeat or u.stuck, "question": u.question, "goals": u.newly, "errors": len(u.errors),
            "words": len(u.text.split()), "heard_as": u.text if u.text != text else None}
    turn_id = _add_turn(identity, session_id, "learner", u.text, confidence, meta)
    for gid in u.newly:
        goals[gid] = True
    step = s["step"] + 1
    open_goals = [g for g in sc.goals if not goals[g.id]]
    nxt = roleplay.next_goal(sc, goals)
    finished = bool(sc.goals) and nxt is None
    db.execute("UPDATE speaking_sessions SET goals_state=?, step=? WHERE id=?", (db.dumps(goals), step, session_id))

    yield {
        "event": "feedback", "goals": goals, "goals_completed_now": u.newly, "scene_complete": finished,
        "heard": u.text,
        "feedback": {"errors": [e.as_dict() for e in u.errors], "correct": u.correct,
                     "corrected": u.corrected if u.errors else None},
        "understood": {"question": u.question, "english": u.english, "repeat": u.repeat, "stuck": u.stuck},
        "usage_warning": usage_warning,
        "server_ms": round((time.perf_counter() - t0) * 1000, 1),
    }
    # Memory write after the instant feedback (it also pushes a real-time memory event).
    extractor.save_findings(tenant_id=identity.tenant_id, student_id=identity.user_id, language=sc.language,
                            errors=u.errors, correct=u.correct, channel="speaking", ref_id=turn_id)

    history = db.query("SELECT speaker, text FROM speaking_turns WHERE session_id=? ORDER BY created_at DESC LIMIT 10",
                       (session_id,))
    messages = [{"role": "system", "content": SPEAK_SYSTEM.format(
        persona=sc.persona, setting=sc.setting, level=_level(s, sc),
        signals=roleplay.signals_for_prompt(u, sc, goals),
        detected="; ".join(f'"{e.span}" -> "{e.fix}"' for e in u.errors) or "none",
        open_goals=", ".join(g.text for g in open_goals) or "all done",
        next_hint=(f"Steer naturally toward: {nxt.text} (a sentence they could use: {nxt.say})." if nxt else
                   f"All goals are done: close the scene warmly, e.g. '{sc.closing}'" if sc.goals else
                   f"Keep the chat going about the learner's chosen topic ({topic}) with a simple, personal question."
                   if (topic := (state.get("settings") or {}).get("topic")) else
                   "Keep the chat going with a simple, personal question about daily life."),
        memory=store.memory_brief_for_prompt(identity.tenant_id, identity.user_id, sc.language, 2).replace("\n", " "),
    ) + ("\nThe learner interrupted you: respond to what they just said, don't finish your old sentence."
         if interrupted else "") + (f"\nNOTE: {safety.note}" if safety.note else "")}]
    for h in reversed(history):
        messages.append({"role": "user" if h["speaker"] == "learner" else "assistant", "content": h["text"]})

    stats = StreamStats()
    buf, spoken, first_ms = "", [], None
    async for piece in stream_llm(LLMRequest(
        messages=messages, task="speaking_reply", temperature=0.6, max_tokens=110,
        usage_ctx={"tenant_id": identity.tenant_id, "user_id": identity.user_id, "feature": "speaking.turn"},
        fallback=lambda: roleplay.offline_reply(sc, goals, u, state, step),
    ), stats):
        buf += piece
        sentences, buf = _pop_sentences(buf)
        for sentence in sentences:
            if first_ms is None:
                first_ms = round((time.perf_counter() - t0) * 1000, 1)
            spoken.append(sentence)
            yield {"event": "sentence", "text": sentence}
    sentences, _ = _pop_sentences(buf, final=True)
    for sentence in sentences:
        if first_ms is None:
            first_ms = round((time.perf_counter() - t0) * 1000, 1)
        spoken.append(sentence)
        yield {"event": "sentence", "text": sentence}

    reply = " ".join(spoken)
    state["last_ai"] = reply
    db.execute("UPDATE speaking_sessions SET state=? WHERE id=?", (db.dumps(state), session_id))
    _add_turn(identity, session_id, "ai", reply, None, {"first_sentence_ms": first_ms})
    yield {"event": "done", "ai_text": reply, "provider": stats.provider, "model": stats.model,
           "first_sentence_ms": first_ms, "total_ms": round((time.perf_counter() - t0) * 1000, 1)}


async def _teacher_turn_stream(
    identity: Identity, s: dict[str, Any], sc: Scenario, text: str, confidence: float | None,
    interrupted: bool, t0: float, alternatives: list[str] | None = None, timing: dict[str, Any] | None = None,
    note: str = "", usage_warning: dict[str, Any] | None = None,
) -> AsyncIterator[dict[str, Any]]:
    """Teacher mode turn: check the repeat-after-me attempt, look up the course books, then stream a
    bilingual reply (English explanation, German in <de>, next phrase to repeat in <practice>)."""
    session_id = s["id"]
    state: dict[str, Any] = db.loads(s.get("state"), {}) or {}
    # 1. pronunciation: compare what speech recognition heard with the phrase the learner was asked to say
    attempt, words = None, []
    target = state.get("target")
    if target:
        check = pronunciation_check(target, text, confidence, alternatives)
        words = check["words"]
        attempt = teacher.evaluate(target, text, check, int(state.get("attempts", 0)))
        if attempt.passed:
            state["learned"] = [*[p for p in state.get("learned", []) if p != target], target]
            state["review"] = [p for p in state.get("review", []) if p != target]
        elif attempt.gave_up and target not in state.get("review", []):
            state["review"] = [*state.get("review", []), target]
        state["attempts"] = attempt.number if not (attempt.passed or attempt.gave_up or attempt.off_topic) else 0

    meta: dict[str, Any] = {**_timing(timing), "words": len(text.split()),
                            "german_share": round(roleplay.german_share(text), 2)}
    if attempt and not attempt.off_topic:
        meta["pron"] = {"target": attempt.target, "passed": attempt.passed, "attempt": attempt.number,
                        "accuracy": attempt.word_accuracy,
                        "fixes": [{"word": c["word"], "heard": c["heard"], "sound": c["sound"], "tip": c["tip"]}
                                  for c in attempt.corrections]}
    meta["help"] = bool(attempt and attempt.off_topic and teacher.ASK_AGAIN_RE.search(text.lower()))
    _add_turn(identity, session_id, "learner", text, confidence, meta)

    # questions: if speech recognition offered several hearings, use the first one the phrasebook understands
    ask = text
    if alternatives and (attempt is None or attempt.off_topic) and not understand.understood(text):
        ask = next((h for h in alternatives if understand.understood(h)), text)

    # 2. course books (RAG): same tenant-scoped hybrid search as the text tutor. Skipped while the learner is
    #    only repeating a phrase (nothing new to look up, saves a query-embedding round trip) and in offline mode
    #    (the phrasebook can't use books, so we don't claim it did).
    hits, grounded = [], False
    if state.get("tutor_id") and (attempt is None or attempt.off_topic) and get_llm().name != "offline":
        hits = await retriever.search(identity.tenant_id, state["tutor_id"], text, top_k=3)
        grounded = retriever.is_grounded(hits)

    db.execute("UPDATE speaking_sessions SET state=?, step=step+1 WHERE id=?", (db.dumps(state), session_id))
    yield {
        "event": "feedback",
        "pronunciation": attempt.public(words) if attempt else None,
        "sources": [{"title": h.source_title, "page": h.page, "section": h.heading_path} for h in hits[:3]]
        if grounded else [],
        "usage_warning": usage_warning,
        "server_ms": round((time.perf_counter() - t0) * 1000, 1),
    }

    # 3. the teacher's reply
    history = db.query("SELECT speaker, text FROM speaking_turns WHERE session_id=? ORDER BY created_at DESC LIMIT 10",
                       (session_id,))
    system = teacher.TEACHER_SYSTEM.format(
        persona=sc.persona, level=_level(s, sc), attempt=teacher.attempt_brief(attempt),
        sources_rule=teacher.SOURCES_RULE_GROUNDED if grounded else teacher.SOURCES_RULE_NONE,
        sources=format_sources(hits) if grounded else "(none)",
        memory=store.memory_brief_for_prompt(identity.tenant_id, identity.user_id, sc.language, 2).replace("\n", " "),
    )
    if interrupted:
        system += "\nThe learner interrupted you: respond to what they just said, don't finish your old sentence."
    if note:
        system += f"\nNOTE: {note}"
    messages = [{"role": "system", "content": system}]
    for h in reversed(history):
        messages.append({"role": "user" if h["speaker"] == "learner" else "assistant", "content": h["text"]})

    stats = StreamStats()
    buf, spoken, first_ms = "", [], None
    async for piece in stream_llm(LLMRequest(
        messages=messages, task="speaking_reply", temperature=0.4, max_tokens=150,
        usage_ctx={"tenant_id": identity.tenant_id, "user_id": identity.user_id, "feature": "speaking.teacher"},
        fallback=lambda: offline_teacher.reply(ask, attempt, state),
    ), stats):
        buf += piece
        sentences, buf = _pop_sentences(buf, keep_tags=True)
        for sentence in sentences:
            first_ms = first_ms or round((time.perf_counter() - t0) * 1000, 1)
            spoken.append(sentence)
            yield {"event": "sentence", "text": sentence}
    for sentence in _pop_sentences(buf, final=True, keep_tags=True)[0]:
        first_ms = first_ms or round((time.perf_counter() - t0) * 1000, 1)
        spoken.append(sentence)
        yield {"event": "sentence", "text": sentence}

    reply = " ".join(spoken)
    _add_turn(identity, session_id, "ai", reply, None)
    # 4. the phrase the learner should say next (the client listens in German for it)
    practice = teacher.last_practice(reply)
    if practice != state.get("target"):
        state["attempts"] = 0
    state["target"] = practice
    db.execute("UPDATE speaking_sessions SET state=? WHERE id=?", (db.dumps(state), session_id))
    yield {"event": "done", "ai_text": reply, "practice": practice, "target_lang": sc.target_lang,
           "provider": stats.provider, "model": stats.model,
           "first_sentence_ms": first_ms, "total_ms": round((time.perf_counter() - t0) * 1000, 1)}


async def learner_turn(identity: Identity, session_id: str, text: str, confidence: float | None,
                       alternatives: list[str] | None = None, timing: dict[str, Any] | None = None) -> dict[str, Any]:
    """Non-streaming variant (same pipeline), for simple clients and tests."""
    result: dict[str, Any] = {}
    async for ev in learner_turn_stream(identity, session_id, text, confidence, alternatives=alternatives,
                                        timing=timing):
        if ev["event"] == "feedback":
            result.update({k: ev[k] for k in ("goals", "goals_completed_now", "scene_complete", "feedback",
                                              "pronunciation", "sources", "usage_warning") if k in ev})
        elif ev["event"] == "safety":
            result["safety"] = {"reason": ev["reason"], "escalated": ev["escalated"]}
        elif ev["event"] == "done":
            result.update({"ai_text": ev["ai_text"], "provider": ev["provider"],
                           "first_sentence_ms": ev["first_sentence_ms"]})
            if "practice" in ev:
                result["practice"] = ev["practice"]
    return result


def _clarity(confidences: list[float]) -> int | None:
    vals = [c for c in confidences if c is not None and c > 0]
    return round(100 * sum(vals) / len(vals)) if vals else None


def end_session(identity: Identity, session_id: str) -> dict[str, Any]:
    s = _load_session(identity, session_id)
    if s["status"] in ("ended", "paused_safety") and s["report"]:
        return db.loads(s["report"])
    sc = _scenario(s["scenario_id"])
    data = speaking_report.build(identity.tenant_id, identity.user_id, s, sc)
    m = data["metrics"]
    learner_conf = [t["confidence"] for t in db.query(
        "SELECT confidence FROM speaking_turns WHERE session_id=? AND speaker='learner'", (session_id,))]
    prof = store.profile(identity.tenant_id, identity.user_id, sc.language)

    strengths = []
    if sc.mode == "teacher" and data["phrases_learned"]:
        n = len(data["phrases_learned"])
        strengths.append(f"You said {n} new German phrase{'s' if n > 1 else ''} correctly")
    if data["goals_completed"]:
        strengths.append(f"Completed {len(data['goals_completed'])} of {len(sc.goals)} scene goals")
    if data["learner_turns"] and not m["mistakes"]:
        strengths.append("No grammar slips detected in this session")
    elif data["learner_turns"] and m["error_free_pct"] >= 70:
        strengths.append(f"{m['error_free_pct']}% of your sentences had no grammar slip")
    if m["german_pct"] >= 90 and data["learner_turns"] >= 2:
        strengths.append("You stayed in German the whole time")
    if m["words"] >= 40:
        strengths.append(f"Good speaking volume: {m['words']} words, {m['unique_words']} different words")
    if m.get("avg_response_s") is not None and m["avg_response_s"] <= 2.5:
        strengths.append(f"Quick answers: you started speaking after {m['avg_response_s']} s on average")
    focus = ([t["label"] for t in m["by_type"]][:3]
             or [s_["label"] for s_ in prof["skills"] if s_["status"] != "strong"][:2])
    report = {
        "session_id": session_id, "scenario": sc.title, "scenario_id": sc.id, "level": _level(s, sc), "mode": sc.mode,
        "duration_s": int(db.now() - s["started_at"]),
        **{k: data[k] for k in ("learner_turns", "words_spoken", "goals_completed", "goals_missed", "corrections",
                                "metrics", "score", "fix_next", "turn_review")},
        "clarity_score": _clarity(learner_conf),
        "clarity_note": "Indicative only: based on speech-recognition confidence, not an official pronunciation score.",
        "strengths": strengths or ["You started a conversation in German. That's the hardest step!"],
        "focus_next": focus,
        "memory_headline": prof["headline"],
    }
    if sc.mode == "teacher":
        report["phrases_learned"] = data["phrases_learned"]
        report["phrases_to_review"] = data["phrases_to_review"]
        report["goals_completed"], report["goals_missed"] = [], []
    # a safety pause stays visible to staff; the learner still gets the report
    status = "paused_safety" if s["status"] == "paused_safety" else "ended"
    db.execute("UPDATE speaking_sessions SET status=?, ended_at=?, report=? WHERE id=?",
               (status, db.now(), db.dumps(report), session_id))
    return report


# ------------------------------------------------------------------------------------------- practice history
def _summary(s: dict[str, Any]) -> dict[str, Any]:
    sc = SCENARIOS.get(s["scenario_id"])
    report = db.loads(s.get("report"), None)
    last = s.get("ended_at") or s.get("metered_at") or s["started_at"]
    return {"session_id": s["id"], "scenario_id": s["scenario_id"], "scenario": sc.title if sc else s["scenario_id"],
            "mode": sc.mode if sc else None, "level": _level(s, sc) if sc else None, "status": s["status"],
            "started_at": s["started_at"], "ended_at": s.get("ended_at"),
            "duration_s": int(report["duration_s"]) if report and report.get("duration_s") is not None
            else int(last - s["started_at"]),
            "score": ((report or {}).get("score") or {}).get("overall")}


def list_sessions(identity: Identity, limit: int = 20, cursor: str | None = None) -> dict[str, Any]:
    """The caller's own sessions, newest first. `cursor` is the `next_cursor` of the previous page."""
    sql = "SELECT * FROM speaking_sessions WHERE tenant_id=? AND student_id=?"
    params: list[Any] = [identity.tenant_id, identity.user_id]
    if cursor:
        try:
            ts, sid = cursor.split("|", 1)
            params += [float(ts), float(ts), sid]
        except ValueError:
            raise HTTPException(400, "Invalid cursor") from None
        sql += " AND (started_at < ? OR (started_at = ? AND id < ?))"
    rows = db.query(sql + " ORDER BY started_at DESC, id DESC LIMIT ?", [*params, limit + 1])
    page = rows[:limit]
    nxt = f"{page[-1]['started_at']!r}|{page[-1]['id']}" if len(rows) > limit else None
    return {"items": [_summary(s) for s in page], "next_cursor": nxt}


def get_session(identity: Identity, session_id: str) -> dict[str, Any]:
    """Transcript + report. Students: their own sessions only. Teachers/admins: sessions in their own tenant
    (the same rule as chat transcripts). Anything else is a 404, so ids from other tenants reveal nothing."""
    s = db.query_one("SELECT * FROM speaking_sessions WHERE id=? AND tenant_id=?", (session_id, identity.tenant_id))
    if not s or (s["student_id"] != identity.user_id and not identity.is_staff):
        raise HTTPException(404, "Session not found")
    turns = db.query("SELECT speaker, text, confidence, created_at FROM speaking_turns WHERE session_id=? "
                     "ORDER BY created_at, rowid", (session_id,))
    return {**_summary(s), "student_id": s["student_id"],
            "settings": (db.loads(s.get("state"), {}) or {}).get("settings"),
            "transcript": turns, "report": db.loads(s.get("report"), None)}


def pronunciation_check(target: str, heard: str, confidence: float | None,
                        alternatives: list[str] | None = None) -> dict[str, Any]:
    """Compare what the learner was asked to say with what speech recognition heard (best of the alternatives)."""
    return pronounce.check(target, heard, confidence, alternatives)
