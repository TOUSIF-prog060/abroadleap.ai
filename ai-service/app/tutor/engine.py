"""The tutor turn: one learner message in, one streamed tutor reply out.

Pipeline (docs/02-architecture.md):
 authorise -> quota -> safety -> rules analysis (Learner Memory, instant) -> retrieval -> prompt
 -> stream reply -> citations -> save -> background deep analysis (LLM) -> memory update"""
from __future__ import annotations

import asyncio
import logging
import random
import re
from typing import Any, AsyncIterator

from fastapi import HTTPException

from .. import db, events
from ..config import settings
from ..knowledge import retriever
from ..memory import extractor, store
from ..memory.extractor import DetectedError
from ..providers.llm import LLMRequest, StreamStats, get_llm, stream_llm
from ..safety import check_input, clean_output
from ..security import Identity
from . import prompts

log = logging.getLogger("leaptutor.tutor")
_background: set[asyncio.Task] = set()


def load_tutor(identity: Identity, tutor_id: str) -> dict[str, Any]:
    tutor = db.query_one("SELECT * FROM tutors WHERE id=? AND tenant_id=?", (tutor_id, identity.tenant_id))
    if not tutor:
        raise HTTPException(404, "Tutor not found")
    if tutor["status"] != "published" and not identity.is_staff:
        raise HTTPException(403, "This tutor is not published yet")
    return tutor


def _quota_ok(identity: Identity) -> bool:
    if identity.is_staff:
        return True
    since = db.now() - 86400
    n = db.query_one(
        "SELECT COUNT(*) AS n FROM messages m JOIN conversations c ON c.id=m.conversation_id "
        "WHERE c.tenant_id=? AND c.student_id=? AND m.role='user' AND m.created_at>?",
        (identity.tenant_id, identity.user_id, since),
    )["n"]
    return n < settings.student_daily_message_limit


def get_or_create_conversation(identity: Identity, tutor: dict, conversation_id: str | None, preview: bool) -> dict:
    if conversation_id:
        conv = db.query_one(
            "SELECT * FROM conversations WHERE id=? AND tenant_id=? AND student_id=?",
            (conversation_id, identity.tenant_id, identity.user_id),
        )
        if not conv:
            raise HTTPException(404, "Conversation not found")
        if conv["tutor_id"] != tutor["id"]:
            raise HTTPException(400, "Conversation belongs to another tutor")
        return conv
    conv_id = db.new_id("conv")
    db.execute(
        "INSERT INTO conversations (id,tenant_id,tutor_id,student_id,is_preview,created_at) VALUES (?,?,?,?,?,?)",
        (conv_id, identity.tenant_id, tutor["id"], identity.user_id, int(preview), db.now()),
    )
    return db.query_one("SELECT * FROM conversations WHERE id=?", (conv_id,))


def _history(conv_id: str, limit: int) -> list[dict[str, str]]:
    rows = db.query(
        "SELECT role, content FROM messages WHERE conversation_id=? ORDER BY created_at DESC LIMIT ?",
        (conv_id, limit * 2),
    )
    return [{"role": r["role"], "content": r["content"]} for r in reversed(rows)]


def _retrieval_query(text: str, history: list[dict[str, str]]) -> str:
    """Cheap standalone-query rewrite: short follow-ups borrow the previous learner question."""
    if len(text.split()) < 6:
        prev = next((h["content"] for h in reversed(history) if h["role"] == "user"), "")
        return f"{prev} {text}".strip()
    return text


def _is_question(text: str) -> bool:
    t = text.strip().lower()
    return t.endswith("?") or bool(re.match(
        r"^(what|how|why|when|which|can|could|is|are|do|does|explain|tell|give|was|wie|warum|wann|welche|kannst|"
        r"erkläre|erklär|bitte)\b", t))


FOLLOW_UPS = [
    "Und was machst du am Wochenende?",
    "Erzähl mir: Was hast du gestern gemacht?",
    "Was trinkst du gern am Morgen?",
    "Wie kommst du zur Schule oder zur Arbeit?",
    "Was möchtest du heute lernen?",
]


def _first_sentences(text: str, n: int = 2) -> str:
    text = re.sub(r"\s+", " ", re.sub(r"[#*|>`]", " ", text)).strip()
    parts = re.split(r"(?<=[.!?])\s+", text)
    return " ".join(parts[:n])


def offline_reply(
    *, tutor: dict, text: str, errors: list[DetectedError], correct: list[str], corrected: str,
    hits: list, grounded: bool, memory_profile: dict, welcome: str | None = None,
) -> str:
    """Deterministic tutor answer used when no LLM is available. Shows every tutor behaviour."""
    parts: list[str] = [welcome] if welcome else []
    if errors:
        e = errors[0]
        parts.append(f'Good try! Let\'s polish it: "{corrected}"')
        parts.append(f"{e.explanation}")
        for extra in errors[1:3]:
            parts.append(f"Also: {extra.explanation}")
        known = {s["category"]: s for s in memory_profile.get("skills", [])}
        prior = known.get(e.category)
        if prior and prior["error_count"] >= 2:
            parts.append(f"This is the same '{e.label}' pattern we've seen {prior['error_count']} times now, "
                         f"so it's worth a quick drill.")
        parts.append(f"Can you write one more sentence using the same rule? ({e.label})")
    elif _is_question(text):
        if grounded and hits:
            h = hits[0]
            parts.append(f"Here's what your course notes say [{h.ref}] ({h.heading_path}): {_first_sentences(h.content, 3)}")
            if len(hits) > 1 and hits[1].bm25 >= settings.min_bm25 and hits[1].heading_path != h.heading_path:
                parts.append(f"Related [{hits[1].ref}]: {_first_sentences(hits[1].content, 1)}")
            parts.append("Now you try: write one example sentence of your own and I'll check it.")
        elif tutor["allow_general_knowledge"]:
            parts.append("I couldn't find this in your course notes, and in offline mode I can only answer from them. "
                         "Tap 'Ask my teacher' and your teacher will answer, or rephrase with words from your lesson.")
        else:
            parts.append("I can't find this in your course material. Tap 'Ask my teacher' and I'll pass it on.")
    elif extractor.rules_de.looks_german(text):
        praise = "Sehr gut! That sentence looks correct."
        if correct:
            labels = [store.taxonomy.get(c).label for c in correct]
            praise += f" Nice use of: {', '.join(labels)}."
        parts.append(praise)
        parts.append(random.choice(FOLLOW_UPS))
    else:
        parts.append("I'm your German tutor. Ask me about a grammar point from your lessons, or write a few sentences "
                     "in German and I'll help you improve them.")
    focus = [s for s in memory_profile.get("skills", []) if s["due_for_review"] and s["status"] != "strong"]
    if focus and not errors:
        parts.append(f"(Memory check: '{focus[0]['label']}' is due for review. Open 'My drills' for a 1-minute practice.)")
    return "\n\n".join(parts)


def _citations(answer: str, hits: list) -> list[dict]:
    used = set(re.findall(r"\[(S\d+)\]", answer))
    return [h.as_public() for h in hits if h.ref in used]


async def run_turn(
    identity: Identity, tutor_id: str, text: str, conversation_id: str | None = None, preview: bool = False,
) -> AsyncIterator[dict[str, Any]]:
    tutor = load_tutor(identity, tutor_id)
    if not _quota_ok(identity):
        raise HTTPException(429, "Daily tutor limit reached. It resets in 24 hours.")
    conv = get_or_create_conversation(identity, tutor, conversation_id, preview)
    is_new_conversation = (conv.get("message_count") or 0) == 0
    language = tutor["target_language"]
    usage_ctx = {"tenant_id": identity.tenant_id, "user_id": identity.user_id, "feature": "tutor.chat"}

    safety = check_input(text)
    user_msg_id = db.new_id("msg")
    db.execute(
        "INSERT INTO messages (id,tenant_id,conversation_id,role,content,created_at) VALUES (?,?,?,?,?,?)",
        (user_msg_id, identity.tenant_id, conv["id"], "user", text[:4000], db.now()),
    )
    db.execute(
        "UPDATE conversations SET title=COALESCE(title, ?), last_message_at=?, message_count=message_count+1 "
        "WHERE id=?", (_title(text), db.now(), conv["id"]),
    )
    if not safety.allowed:
        if safety.escalate:
            _escalate(identity, tutor, conv["id"], user_msg_id, "safety", text)
        yield {"event": "meta", "conversation_id": conv["id"], "sources": [], "detected_errors": [], "grounded": False}
        yield {"event": "token", "text": safety.reply}
        msg_id = _save_assistant(identity, conv["id"], safety.reply, [], [], [], "safety", 0)
        yield {"event": "done", "message_id": msg_id, "citations": [], "memory": {"errors": [], "correct": []}}
        return

    history = _history(conv["id"], settings.history_turns)[:-1]  # exclude the message we just stored
    errors, correct, corrected = extractor.analyse_now(text, language)
    hits = await retriever.search(identity.tenant_id, tutor["id"], _retrieval_query(text, history))
    grounded = retriever.is_grounded(hits)
    mem_profile = store.profile(identity.tenant_id, identity.user_id, language)
    memory_brief = store.memory_brief_for_prompt(identity.tenant_id, identity.user_id, language)
    welcome = None
    if is_new_conversation and not preview:
        past = store.recent_sessions(identity.tenant_id, identity.user_id, 1, exclude_conversation=conv["id"])
        if past:
            p = past[0]
            topic = f" we worked on {p['patterns'][0]}" if p["patterns"] else f" you did '{p['title']}'"
            welcome = f"Welcome back! Last time ({p['when']}, {p['kind']}){topic}."

    yield {
        "event": "meta", "conversation_id": conv["id"], "grounded": grounded,
        "sources": [h.as_public() for h in hits],
        "detected_errors": [e.as_dict() for e in errors],
        "memory_focus": mem_profile["focus"], "provider": get_llm().name,
    }

    lang_name = prompts.LANG_NAMES.get(language, language)
    rule = prompts.GROUNDED_RULE if grounded else (
        prompts.NOT_GROUNDED_GENERAL if tutor["allow_general_knowledge"] else prompts.NOT_GROUNDED_STRICT
    ).format(target_language=lang_name)
    system = prompts.TUTOR_SYSTEM.format(
        tutor_name=tutor["name"], institute=identity.tenant_id, persona=tutor["persona"],
        target_language=lang_name, explain_language=prompts.LANG_NAMES.get(tutor["explain_language"], "English"),
        level=tutor["level"], tone=tutor["tone"], teacher_instructions=tutor["teacher_instructions"] or "(none)",
        memory=memory_brief, detected=prompts.format_detected(errors), grounding_rule=rule,
        safety_note=(f"NOTE: {safety.note}\n" if safety.note else "") + (
            "This is the FIRST message of a new conversation: briefly welcome the learner back and connect to "
            "their last session (see LEARNER MEMORY) in one short sentence.\n" if welcome else ""),
        sources=prompts.format_sources(hits if grounded else hits[:2]),
    )
    req = LLMRequest(
        messages=[{"role": "system", "content": system}, *history, {"role": "user", "content": text}],
        task="tutor_reply", temperature=0.4, max_tokens=450, usage_ctx=usage_ctx,
        fallback=lambda: offline_reply(tutor=tutor, text=text, errors=errors, correct=correct, corrected=corrected,
                                       hits=hits, grounded=grounded, memory_profile=mem_profile, welcome=welcome),
    )
    stats = StreamStats()
    pieces: list[str] = []
    async for piece in stream_llm(req, stats):
        pieces.append(piece)
        yield {"event": "token", "text": piece}

    answer = clean_output("".join(pieces))
    valid_refs = {h.ref for h in hits}
    answer = re.sub(r"\s?\[(S\d+)\]", lambda m: m.group(0) if m.group(1) in valid_refs else "", answer)
    citations = _citations(answer, hits)
    msg_id = _save_assistant(identity, conv["id"], answer, citations, [h.as_public() for h in hits],
                             [e.as_dict() for e in errors], f"{stats.provider}:{stats.model}", stats.latency_ms)

    if not preview:
        extractor.save_findings(tenant_id=identity.tenant_id, student_id=identity.user_id, language=language,
                                errors=errors, correct=correct, channel="chat", ref_id=user_msg_id)
        _spawn_deep_analysis(identity, text, language, tutor["level"], errors, user_msg_id, usage_ctx)

    yield {
        "event": "done", "message_id": msg_id, "conversation_id": conv["id"], "citations": citations,
        "answer": answer,  # final cleaned text: clients should replace the streamed text with it
        "handover_offered": not grounded,  # AI-AC-02: no approved source -> offer "Ask my teacher"
        "ai_generated": True,               # client rule: AI output is always labelled
        "grounded": grounded, "provider": stats.provider, "model": stats.model,
        "latency_ms": stats.latency_ms, "first_token_ms": stats.first_token_ms,
        "memory": {"errors": [e.as_dict() for e in errors], "correct": correct},
    }


def _title(text: str) -> str:
    t = re.sub(r"\s+", " ", text).strip()
    return t if len(t) <= 60 else t[:57].rstrip() + "..."


def _save_assistant(identity, conv_id, content, citations, retrieval, detected, provider, latency_ms) -> str:
    msg_id = db.new_id("msg")
    db.execute("UPDATE conversations SET last_message_at=?, message_count=message_count+1 WHERE id=?",
               (db.now(), conv_id))
    db.execute(
        "INSERT INTO messages (id,tenant_id,conversation_id,role,content,citations,retrieval,detected_errors,provider,"
        "latency_ms,created_at) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
        (msg_id, identity.tenant_id, conv_id, "assistant", content, db.dumps(citations), db.dumps(retrieval),
         db.dumps(detected), provider, latency_ms, db.now()),
    )
    return msg_id


def _spawn_deep_analysis(identity, text, language, level, errors, ref_id, usage_ctx) -> None:
    async def job() -> None:
        extra = await extractor.deep_analyse(text=text, language=language, level=level, already=errors,
                                             usage_ctx=usage_ctx)
        if extra:
            extractor.save_findings(tenant_id=identity.tenant_id, student_id=identity.user_id, language=language,
                                    errors=extra, correct=[], channel="chat", ref_id=ref_id)
    if get_llm().name == "offline":
        return
    task = asyncio.create_task(job())
    _background.add(task)
    task.add_done_callback(_background.discard)


def _escalate(identity: Identity, tutor: dict, conv_id: str, message_id: str | None, reason: str, question: str) -> str:
    context = [{"role": m["role"], "text": m["content"]} for m in _history(conv_id, 3)][-5:]
    return escalate(identity, reason, question, tutor_id=tutor["id"], conversation_id=conv_id, message_id=message_id,
                    context=context)


def escalate(identity: Identity, reason: str, question: str, *, channel: str = "chat", tutor_id: str | None = None,
             conversation_id: str | None = None, speaking_session_id: str | None = None,
             message_id: str | None = None, context: list[dict[str, Any]] | None = None) -> str:
    """Hand over to a human (AI-FR-08), for chat and voice. Safety hand-overs also emit `ai.safety.escalated`."""
    esc_id = db.new_id("esc")
    db.execute(
        "INSERT INTO tutor_escalations (id,tenant_id,tutor_id,conversation_id,speaking_session_id,channel,message_id,"
        "student_id,reason,question,context,created_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
        (esc_id, identity.tenant_id, tutor_id, conversation_id, speaking_session_id, channel, message_id,
         identity.user_id, reason, question[:2000], db.dumps(context or []), db.now()),
    )
    if reason == "safety":
        events.emit(identity.tenant_id, "ai.safety.escalated", {
            "escalation_id": esc_id, "student_id": identity.user_id, "channel": channel,
            "conversation_id": conversation_id, "speaking_session_id": speaking_session_id})
    return esc_id


def ask_teacher(identity: Identity, tutor_id: str, conversation_id: str, question: str | None) -> str:
    tutor = load_tutor(identity, tutor_id)
    conv = db.query_one("SELECT * FROM conversations WHERE id=? AND tenant_id=? AND student_id=?",
                        (conversation_id, identity.tenant_id, identity.user_id))
    if not conv:
        raise HTTPException(404, "Conversation not found")
    if not question:
        last = db.query_one("SELECT content FROM messages WHERE conversation_id=? AND role='user' "
                            "ORDER BY created_at DESC LIMIT 1", (conversation_id,))
        question = last["content"] if last else ""
    return _escalate(identity, tutor, conversation_id, None, "student_request", question)
