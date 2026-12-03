"""Speaking Room engine: voice roleplay turns + session report + pronunciation check.

Audio never reaches this service in the prototype: the browser (or mobile app) does speech-to-text and
text-to-speech, and sends the transcript + recognition confidence. This keeps the AI layer free and
provider-independent. Production upgrade path (server-side STT/TTS, LiveKit) is in docs/07-speaking-room.md."""
from __future__ import annotations

import difflib
import re
import time
from typing import Any, AsyncIterator

from fastapi import HTTPException

from .. import db
from ..memory import extractor, store
from ..providers.llm import LLMRequest, StreamStats, stream_llm
from ..security import Identity
from .scenarios import FREE_TALK_QUESTIONS, SCENARIOS, Scenario

SPEAK_SYSTEM = """You are {persona} Scene: {setting}
You are talking with a {level} learner of German. This is SPOKEN conversation: everything you write is read aloud.
- Speak ONLY German. Max 2 short sentences. Simple words for {level}. No lists, emojis, brackets or markdown.
- Stay in character. End your turn with something the learner can answer.
- Correction style: RECAST. If the learner made a mistake, repeat their idea correctly inside your natural reply
  (never say "wrong"). Verified mistakes in the last turn: {detected}
- If the learner says they don't understand or uses English, repeat more slowly with simpler words.
- Scene goals for the learner (never read them out). Still open: {open_goals}
  {next_hint}
- Learner memory (weak points to gently practise): {memory}"""


PHRASE_RECAST = {"accusative_masculine", "dative_preposition", "nach_zu_hause", "dative_feeling"}


def _scenario(scenario_id: str) -> Scenario:
    sc = SCENARIOS.get(scenario_id)
    if not sc:
        raise HTTPException(404, "Scenario not found")
    return sc


def start_session(identity: Identity, scenario_id: str) -> dict[str, Any]:
    sc = _scenario(scenario_id)
    session_id = db.new_id("spk")
    goals = {g.id: False for g in sc.goals}
    db.execute(
        "INSERT INTO speaking_sessions (id,tenant_id,student_id,scenario_id,goals_state,started_at) VALUES (?,?,?,?,?,?)",
        (session_id, identity.tenant_id, identity.user_id, scenario_id, db.dumps(goals), db.now()),
    )
    opening = sc.opening
    past = [p for p in store.recent_sessions(identity.tenant_id, identity.user_id, 3) if p["kind"] == "speaking"]
    if past and sc.id == "free_talk":
        opening = "Hallo, schön, dich wiederzusehen! Wie geht's dir heute?"
    _add_turn(identity, session_id, "ai", opening, None)
    return {"session_id": session_id, "scenario": sc.public(), "ai_text": opening, "goals": goals,
            "returning": bool(past)}


def _add_turn(identity: Identity, session_id: str, speaker: str, text: str, confidence: float | None) -> str:
    turn_id = db.new_id("trn")
    db.execute(
        "INSERT INTO speaking_turns (id,tenant_id,session_id,speaker,text,confidence,created_at) VALUES (?,?,?,?,?,?,?)",
        (turn_id, identity.tenant_id, session_id, speaker, text, confidence, db.now()),
    )
    return turn_id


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


def _offline_reply(sc: Scenario, goals: dict, newly: list[str], errors, corrected: str, step: int) -> str:
    parts: list[str] = []
    if errors:
        e = errors[0]
        if e.category in PHRASE_RECAST:
            parts.append(f"Aha, {e.fix}!")          # natural recast of the corrected phrase
        else:
            parts.append(f"Ah, Sie meinen: {corrected}")
    for gid in newly:
        g = next(g for g in sc.goals if g.id == gid)
        parts.append(g.react)
    open_goals = [g for g in sc.goals if not goals[g.id]]
    if sc.goals and not open_goals:
        parts.append(sc.closing)
    elif open_goals:
        if not (parts and parts[-1].rstrip().endswith("?")):
            parts.append(open_goals[0].ask)
    else:  # free talk
        parts.append(FREE_TALK_QUESTIONS[step % len(FREE_TALK_QUESTIONS)])
    return " ".join(p for p in parts if p)


_SENTENCE_END = re.compile(r"([.!?…]+)(\s+|$)")


def _pop_sentences(buf: str, final: bool = False) -> tuple[list[str], str]:
    """Split streamed text into speakable sentences as early as possible.
    A sentence is released at . ! ? (or at a comma once it is long), so text-to-speech can start
    on sentence 1 while the model is still writing sentence 2."""
    out: list[str] = []
    while True:
        m = _SENTENCE_END.search(buf)
        if m and m.end() >= 6:
            out.append(buf[:m.end()].strip())
            buf = buf[m.end():]
            continue
        if len(buf) > 90 and "," in buf[40:]:
            cut = buf.index(",", 40) + 1
            out.append(buf[:cut].strip())
            buf = buf[cut:]
            continue
        break
    if final and buf.strip():
        out.append(buf.strip())
        buf = ""
    return [_for_speech(x) for x in out if _for_speech(x)], buf


async def learner_turn_stream(
    identity: Identity, session_id: str, text: str, confidence: float | None, interrupted: bool = False,
) -> AsyncIterator[dict[str, Any]]:
    """One spoken turn, streamed.
    Events: `feedback` (instant: corrections + goals, before the model starts),
            `sentence` (each speakable sentence as soon as it is complete), `done`."""
    t0 = time.perf_counter()
    s = _load_session(identity, session_id)
    if s["status"] != "live":
        raise HTTPException(409, "Session already ended")
    sc = _scenario(s["scenario_id"])
    goals: dict[str, bool] = db.loads(s["goals_state"], {})
    turn_id = _add_turn(identity, session_id, "learner", text, confidence)

    errors, correct, corrected = extractor.analyse_now(text, sc.language)
    newly = []
    for g in sc.goals:
        if not goals.get(g.id) and re.search(g.triggers, text, re.IGNORECASE):
            goals[g.id] = True
            newly.append(g.id)
    step = s["step"] + 1
    open_goals = [g for g in sc.goals if not goals[g.id]]
    finished = bool(sc.goals) and not open_goals
    db.execute("UPDATE speaking_sessions SET goals_state=?, step=? WHERE id=?", (db.dumps(goals), step, session_id))

    yield {
        "event": "feedback", "goals": goals, "goals_completed_now": newly, "scene_complete": finished,
        "feedback": {"errors": [e.as_dict() for e in errors], "correct": correct,
                     "corrected": corrected if errors else None},
        "server_ms": round((time.perf_counter() - t0) * 1000, 1),
    }
    # Memory write after the instant feedback (it also pushes a real-time memory event).
    extractor.save_findings(tenant_id=identity.tenant_id, student_id=identity.user_id, language=sc.language,
                            errors=errors, correct=correct, channel="speaking", ref_id=turn_id)

    history = db.query("SELECT speaker, text FROM speaking_turns WHERE session_id=? ORDER BY created_at DESC LIMIT 10",
                       (session_id,))
    messages = [{"role": "system", "content": SPEAK_SYSTEM.format(
        persona=sc.persona, setting=sc.setting, level=sc.level,
        detected="; ".join(f'"{e.span}" -> "{e.fix}"' for e in errors) or "none",
        open_goals=", ".join(g.text for g in open_goals) or "all done",
        next_hint=(f"Steer naturally toward: {open_goals[0].text}." if open_goals else
                   f"All goals are done: close the scene warmly, e.g. '{sc.closing}'" if sc.goals else
                   "Keep the chat going with a simple question about daily life."),
        memory=store.memory_brief_for_prompt(identity.tenant_id, identity.user_id, sc.language, 2).replace("\n", " "),
    ) + ("\nThe learner interrupted you: respond to what they just said, don't finish your old sentence."
         if interrupted else "")}]
    for h in reversed(history):
        messages.append({"role": "user" if h["speaker"] == "learner" else "assistant", "content": h["text"]})

    stats = StreamStats()
    buf, spoken, first_ms = "", [], None
    async for piece in stream_llm(LLMRequest(
        messages=messages, task="speaking_reply", temperature=0.6, max_tokens=120,
        usage_ctx={"tenant_id": identity.tenant_id, "user_id": identity.user_id, "feature": "speaking.turn"},
        fallback=lambda: _offline_reply(sc, goals, newly, errors, corrected, step),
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
    _add_turn(identity, session_id, "ai", reply, None)
    yield {"event": "done", "ai_text": reply, "provider": stats.provider, "model": stats.model,
           "first_sentence_ms": first_ms, "total_ms": round((time.perf_counter() - t0) * 1000, 1)}


async def learner_turn(identity: Identity, session_id: str, text: str, confidence: float | None) -> dict[str, Any]:
    """Non-streaming variant (same pipeline), for simple clients and tests."""
    result: dict[str, Any] = {}
    async for ev in learner_turn_stream(identity, session_id, text, confidence):
        if ev["event"] == "feedback":
            result.update({k: ev[k] for k in ("goals", "goals_completed_now", "scene_complete", "feedback")})
        elif ev["event"] == "done":
            result.update({"ai_text": ev["ai_text"], "provider": ev["provider"],
                           "first_sentence_ms": ev["first_sentence_ms"]})
    return result


def _clarity(confidences: list[float]) -> int | None:
    vals = [c for c in confidences if c is not None and c > 0]
    return round(100 * sum(vals) / len(vals)) if vals else None


def end_session(identity: Identity, session_id: str) -> dict[str, Any]:
    s = _load_session(identity, session_id)
    if s["status"] == "ended" and s["report"]:
        return db.loads(s["report"])
    sc = _scenario(s["scenario_id"])
    goals = db.loads(s["goals_state"], {})
    turns = db.query("SELECT * FROM speaking_turns WHERE session_id=? ORDER BY created_at", (session_id,))
    learner = [t for t in turns if t["speaker"] == "learner"]
    turn_ids = [t["id"] for t in learner]
    errors = db.query(
        f"SELECT category, original, corrected, explanation FROM learner_errors WHERE tenant_id=? AND ref_id IN "
        f"({','.join('?' * len(turn_ids))}) ORDER BY created_at", [identity.tenant_id, *turn_ids],
    ) if turn_ids else []
    words = sum(len(t["text"].split()) for t in learner)
    duration = (db.now() - s["started_at"])
    prof = store.profile(identity.tenant_id, identity.user_id, sc.language)
    done = [g.text for g in sc.goals if goals.get(g.id)]
    missed = [g.text for g in sc.goals if not goals.get(g.id)]
    categories = sorted({e["category"] for e in errors})
    strengths = []
    if done:
        strengths.append(f"Completed {len(done)} of {len(sc.goals)} scene goals")
    if learner and not errors:
        strengths.append("No grammar slips detected in this session")
    if words >= 40:
        strengths.append(f"Good speaking volume: {words} words")
    focus = [store.taxonomy.get(c).label for c in categories][:3] or \
            [s_["label"] for s_ in prof["skills"] if s_["status"] != "strong"][:2]
    report = {
        "session_id": session_id, "scenario": sc.title, "level": sc.level,
        "duration_s": int(duration), "learner_turns": len(learner), "words_spoken": words,
        "goals_completed": done, "goals_missed": missed,
        "clarity_score": _clarity([t["confidence"] for t in learner]),
        "clarity_note": "Indicative only: based on speech-recognition confidence, not an official pronunciation score.",
        "corrections": [{"you_said": e["original"], "better": e["corrected"], "why": e["explanation"],
                         "label": store.taxonomy.get(e["category"]).label} for e in errors],
        "strengths": strengths or ["You started a conversation in German. That's the hardest step!"],
        "focus_next": focus,
        "memory_headline": prof["headline"],
    }
    db.execute("UPDATE speaking_sessions SET status='ended', ended_at=?, report=? WHERE id=?",
               (db.now(), db.dumps(report), session_id))
    return report


def pronunciation_check(target: str, heard: str, confidence: float | None) -> dict[str, Any]:
    """Compare what the learner was asked to say with what speech recognition heard."""
    def words(t: str) -> list[str]:
        return re.findall(r"[a-zäöüß]+", t.lower())
    tw, hw = words(target), words(heard)
    sm = difflib.SequenceMatcher(None, tw, hw)
    matched = set()
    for block in sm.get_matching_blocks():
        matched.update(range(block.a, block.a + block.size))
    word_results = [{"word": w, "ok": i in matched} for i, w in enumerate(tw)]
    accuracy = round(100 * len(matched) / len(tw)) if tw else 0
    score = round(accuracy * (0.7 + 0.3 * (confidence if confidence is not None else 0.8)))
    missed = [w["word"] for w in word_results if not w["ok"]]
    return {
        "score": score, "word_accuracy": accuracy, "words": word_results,
        "tip": "Perfect! Try a little faster." if not missed else f"Practise these words: {', '.join(missed[:4])}",
        "note": "Indicative practice score based on browser speech recognition.",
    }
