"""Learner Memory store: evidence (learner_errors) + per-skill state (skill_memory = "Error DNA").

Mastery model (simple, explainable, tunable - see docs/06-learner-memory.md):
* new skill starts at 0.50
* error (any channel)        -> mastery -= 0.12 (floor 0.05), review due now, interval reset to 1 day
* correct use in chat/voice  -> mastery += 0.08 * (1 - mastery)
* correct test answer        -> mastery += 0.12 * (1 - mastery)
* correct drill answer       -> mastery += 0.20 * (1 - mastery), interval *= 2.5 (max 30 days)
Status: < 0.40 needs work | < 0.75 improving | >= 0.75 strong

Performance (docs/13-performance-and-scale.md):
* profile() runs 3 aggregate queries regardless of how many skills a learner has (no N+1).
* the prompt brief (memory + recent sessions) is cached per learner and invalidated on every write,
  so a tutor/speaking turn usually costs zero memory queries.
* every write publishes a real-time event (memory/events.py)."""
from __future__ import annotations

import math
import threading
import time
from typing import Any

from .. import db
from . import events, taxonomy

DAY = 86400.0

# --------------------------------------------------------------------------- brief cache
_cache_lock = threading.Lock()
_brief_cache: dict[tuple[str, str, str], tuple[float, str]] = {}
_BRIEF_TTL_S = 60.0  # safety net for multi-worker setups; local writes invalidate immediately


def _invalidate(tenant_id: str, student_id: str) -> None:
    with _cache_lock:
        for key in [k for k in _brief_cache if k[0] == tenant_id and k[1] == student_id]:
            _brief_cache.pop(key, None)


def _ensure(tenant_id: str, student_id: str, language: str, category: str) -> dict[str, Any]:
    db.execute(
        "INSERT OR IGNORE INTO skill_memory (tenant_id,student_id,language,category,next_review_at) VALUES (?,?,?,?,?)",
        (tenant_id, student_id, language, category, db.now()),
    )
    return db.query_one(
        "SELECT * FROM skill_memory WHERE tenant_id=? AND student_id=? AND language=? AND category=?",
        (tenant_id, student_id, language, category),
    )


def _after_write(tenant_id: str, student_id: str, event: dict[str, Any]) -> None:
    _invalidate(tenant_id, student_id)
    events.publish(tenant_id, student_id, {**event, "at": db.now()})


def record_error(
    *, tenant_id: str, student_id: str, language: str, category: str, original: str, corrected: str,
    explanation: str, channel: str, ref_id: str | None, detector: str, at: float | None = None,
    span: str | None = None, fix: str | None = None, publish: bool = True,
) -> str:
    at = at or db.now()
    category = category if category in taxonomy.CATEGORIES else "other"
    err_id = db.new_id("err")
    db.execute(
        "INSERT INTO learner_errors (id,tenant_id,student_id,language,category,original,corrected,span,fix,"
        "explanation,channel,ref_id,detector,created_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
        (err_id, tenant_id, student_id, language, category, original, corrected, span, fix, explanation, channel,
         ref_id, detector, at),
    )
    s = _ensure(tenant_id, student_id, language, category)
    mastery = max(0.05, s["mastery"] - 0.12)
    db.execute(
        "UPDATE skill_memory SET error_count=error_count+1, mastery=?, interval_days=1, next_review_at=?, "
        "last_error_at=MAX(COALESCE(last_error_at,0), ?) WHERE tenant_id=? AND student_id=? AND language=? AND category=?",
        (mastery, min(at, db.now()), at, tenant_id, student_id, language, category),
    )
    if publish:
        _after_write(tenant_id, student_id, {
            "type": "error", "category": category, "label": taxonomy.get(category).label, "channel": channel,
            "span": span, "fix": fix, "mastery": round(mastery, 3), "previous_mastery": round(s["mastery"], 3),
        })
    else:
        _invalidate(tenant_id, student_id)
    return err_id


def _raise_mastery(tenant_id, student_id, language, category, strength, event_type, channel, publish=True,
                   schedule: bool = False) -> float:
    s = _ensure(tenant_id, student_id, language, category)
    mastery = s["mastery"] + strength * (1 - s["mastery"])
    if schedule:
        interval = min(30.0, s["interval_days"] * 2.5)
        db.execute(
            "UPDATE skill_memory SET correct_count=correct_count+1, mastery=?, interval_days=?, next_review_at=?, "
            "last_correct_at=? WHERE tenant_id=? AND student_id=? AND language=? AND category=?",
            (mastery, interval, db.now() + interval * DAY, db.now(), tenant_id, student_id, language, category),
        )
    else:
        db.execute(
            "UPDATE skill_memory SET correct_count=correct_count+1, mastery=?, last_correct_at=? "
            "WHERE tenant_id=? AND student_id=? AND language=? AND category=?",
            (mastery, db.now(), tenant_id, student_id, language, category),
        )
    if publish:
        _after_write(tenant_id, student_id, {
            "type": event_type, "category": category, "label": taxonomy.get(category).label, "channel": channel,
            "mastery": round(mastery, 3), "previous_mastery": round(s["mastery"], 3),
        })
    return mastery


def record_correct_use(*, tenant_id: str, student_id: str, language: str, category: str, strength: float = 0.08,
                       channel: str = "chat", publish: bool = True) -> float:
    return _raise_mastery(tenant_id, student_id, language, category, strength, "correct", channel, publish)


def record_test_success(*, tenant_id: str, student_id: str, language: str, category: str) -> float:
    return _raise_mastery(tenant_id, student_id, language, category, 0.12, "test_correct", "test")


def record_drill_success(*, tenant_id: str, student_id: str, language: str, category: str) -> float:
    return _raise_mastery(tenant_id, student_id, language, category, 0.20, "drill_correct", "drill", schedule=True)


# --------------------------------------------------------------------------- reads
def _status(mastery: float, error_count: int = 1) -> str:
    if error_count == 0:
        return "strong"  # only ever used correctly
    return "needs_work" if mastery < 0.4 else "improving" if mastery < 0.75 else "strong"


def _priority(row: dict[str, Any], now: float) -> float:
    recency = 1.0
    if row["last_error_at"]:
        days = (now - row["last_error_at"]) / DAY
        recency = 1.0 + max(0.0, 1.0 - days / 14)   # errors in the last 2 weeks weigh up to 2x
    return (1 - row["mastery"]) * (1 + math.log1p(row["error_count"])) * recency


def profile(tenant_id: str, student_id: str, language: str = "de") -> dict[str, Any]:
    """The Error DNA. Exactly 3 queries, whatever the number of skills."""
    now = db.now()
    key = (tenant_id, student_id, language)
    rows = db.query("SELECT * FROM skill_memory WHERE tenant_id=? AND student_id=? AND language=?", key)
    stats = {r["category"]: r for r in db.query(
        "SELECT category, SUM(created_at > ?) AS last7, SUM(created_at <= ? AND created_at > ?) AS prev7, "
        "GROUP_CONCAT(DISTINCT channel) AS channels, COUNT(*) AS n FROM learner_errors "
        "WHERE tenant_id=? AND student_id=? AND language=? GROUP BY category",
        (now - 7 * DAY, now - 7 * DAY, now - 14 * DAY, *key))}
    examples: dict[str, list[dict]] = {}
    for e in db.query(
        "SELECT category, original, corrected, span, fix, explanation, channel, created_at FROM ("
        " SELECT *, ROW_NUMBER() OVER (PARTITION BY category ORDER BY created_at DESC) AS rn FROM learner_errors"
        " WHERE tenant_id=? AND student_id=? AND language=?) WHERE rn <= 3 ORDER BY created_at DESC", key):
        examples.setdefault(e.pop("category"), []).append(e)

    skills = []
    for r in rows:
        cat = taxonomy.get(r["category"])
        st = stats.get(r["category"], {})
        recent, previous = st.get("last7") or 0, st.get("prev7") or 0
        skills.append({
            "category": r["category"], "label": cat.label, "rule": cat.rule,
            "example_wrong": cat.wrong, "example_right": cat.right,
            "mastery": round(r["mastery"], 3), "status": _status(r["mastery"], r["error_count"]),
            "error_count": r["error_count"], "correct_count": r["correct_count"],
            "errors_last_7d": recent, "errors_prev_7d": previous,
            "trend": "better" if recent < previous else "worse" if recent > previous else "steady",
            "seen_in": sorted((st.get("channels") or "").split(",")) if st.get("channels") else [],
            "due_for_review": r["error_count"] > 0 and r["next_review_at"] <= now,
            "next_review_at": r["next_review_at"],
            "last_error_at": r["last_error_at"],
            "priority": round(_priority(r, now), 3),
            "recent_examples": examples.get(r["category"], []),
        })
    skills.sort(key=lambda s: -s["priority"])
    focus = [s for s in skills if s["status"] != "strong"][:3]
    headline = None
    if focus:
        top = focus[0]
        where = " and ".join(top["seen_in"]) if top["seen_in"] else "practice"
        headline = (f"#1 pattern to fix: {top['label']} - {top['error_count']} slip(s) across {where}. "
                    f"Mastery {int(top['mastery'] * 100)}%.")
    total = sum((v.get("n") or 0) for v in stats.values())
    return {
        "student_id": student_id, "language": language, "headline": headline,
        "total_errors": total, "skills_tracked": len(skills),
        "focus": [s["category"] for s in focus],
        "due_count": sum(1 for s in skills if s["due_for_review"] and s["status"] != "strong"),
        "overall_mastery": round(sum(s["mastery"] for s in skills) / len(skills), 3) if skills else None,
        "skills": skills,
    }


def _ago(ts: float) -> str:
    days = int((time.time() - ts) // DAY)
    return "today" if days <= 0 else "yesterday" if days == 1 else f"{days} days ago"


def recent_sessions(tenant_id: str, student_id: str, limit: int = 3,
                    exclude_conversation: str | None = None) -> list[dict[str, Any]]:
    """Episodic memory: what happened in the learner's last chats and speaking sessions (2 queries)."""
    chats = db.query(
        "SELECT c.id, c.title, c.created_at, COALESCE(c.last_message_at, c.created_at) AS last_at, c.message_count, "
        " (SELECT GROUP_CONCAT(DISTINCT e.category) FROM learner_errors e JOIN messages m ON m.id=e.ref_id "
        "   WHERE m.conversation_id=c.id) AS cats "
        "FROM conversations c WHERE c.tenant_id=? AND c.student_id=? AND c.is_preview=0 AND c.id IS NOT ? "
        "AND c.message_count > 0 ORDER BY last_at DESC LIMIT ?",
        (tenant_id, student_id, exclude_conversation, limit))
    talks = db.query(
        "SELECT s.id, s.scenario_id, s.started_at AS last_at, s.status, "
        " (SELECT GROUP_CONCAT(DISTINCT e.category) FROM learner_errors e JOIN speaking_turns t ON t.id=e.ref_id "
        "   WHERE t.session_id=s.id) AS cats, "
        " (SELECT COUNT(*) FROM speaking_turns t WHERE t.session_id=s.id AND t.speaker='learner') AS turns "
        "FROM speaking_sessions s WHERE s.tenant_id=? AND s.student_id=? ORDER BY s.started_at DESC LIMIT ?",
        (tenant_id, student_id, limit))
    out = []
    for c in chats:
        out.append({"kind": "chat", "id": c["id"], "title": c["title"] or "Tutor chat", "at": c["last_at"],
                    "when": _ago(c["last_at"]), "messages": c["message_count"],
                    "patterns": [taxonomy.get(x).label for x in (c["cats"] or "").split(",") if x]})
    for t in talks:
        if not t["turns"]:
            continue
        from ..speaking.scenarios import SCENARIOS  # local import avoids a cycle
        sc = SCENARIOS.get(t["scenario_id"])
        out.append({"kind": "speaking", "id": t["id"], "title": sc.title if sc else t["scenario_id"],
                    "at": t["last_at"], "when": _ago(t["last_at"]), "messages": t["turns"],
                    "patterns": [taxonomy.get(x).label for x in (t["cats"] or "").split(",") if x]})
    out.sort(key=lambda x: -x["at"])
    return out[:limit]


def memory_brief_for_prompt(tenant_id: str, student_id: str, language: str = "de", limit: int = 3,
                            include_sessions: bool = True) -> str:
    """Compact, tutor-facing summary injected into every tutor / speaking prompt. Cached per learner."""
    key = (tenant_id, student_id, f"{language}:{limit}:{int(include_sessions)}")
    with _cache_lock:
        hit = _brief_cache.get(key)
        if hit and time.time() - hit[0] < _BRIEF_TTL_S:
            return hit[1]
    p = profile(tenant_id, student_id, language)
    lines = []
    for s in [s for s in p["skills"] if s["status"] != "strong"][:limit]:
        ex = s["recent_examples"][0] if s["recent_examples"] else None
        example = f' e.g. said "{ex["original"]}" (correct: "{ex["corrected"]}")' if ex else ""
        lines.append(f"- {s['label']} (mastery {int(s['mastery'] * 100)}%, {s['error_count']} errors){example}")
    strong = [s["label"] for s in p["skills"] if s["status"] == "strong"][:3]
    if strong:
        lines.append(f"- Now strong at: {', '.join(strong)} (praise if used correctly)")
    if include_sessions:
        for sess in recent_sessions(tenant_id, student_id, 3):
            pats = f" - worked on: {', '.join(sess['patterns'])}" if sess["patterns"] else ""
            lines.append(f"- Past session ({sess['when']}, {sess['kind']}): {sess['title']}{pats}")
    text = "\n".join(lines) if lines else "- No history yet. Observe and be encouraging."
    with _cache_lock:
        _brief_cache[key] = (time.time(), text)
    return text


def timeline(tenant_id: str, student_id: str, limit: int = 30) -> list[dict[str, Any]]:
    rows = db.query(
        "SELECT id, category, original, corrected, span, fix, explanation, channel, detector, created_at "
        "FROM learner_errors WHERE tenant_id=? AND student_id=? ORDER BY created_at DESC LIMIT ?",
        (tenant_id, student_id, limit),
    )
    for r in rows:
        r["label"] = taxonomy.get(r["category"]).label
    return rows


def journey(tenant_id: str, student_id: str, limit: int = 20) -> list[dict[str, Any]]:
    """Everything the learner did, newest first: chats, speaking sessions, tests."""
    items = recent_sessions(tenant_id, student_id, limit)
    for a in db.query(
        "SELECT id, title, kind, score, max_score, submitted_at, started_at FROM assessment_attempts "
        "WHERE tenant_id=? AND student_id=? AND submitted_at IS NOT NULL ORDER BY submitted_at DESC LIMIT ?",
        (tenant_id, student_id, limit)):
        items.append({"kind": "test", "id": a["id"], "title": a["title"], "at": a["submitted_at"],
                      "when": _ago(a["submitted_at"]), "score": a["score"], "max_score": a["max_score"],
                      "patterns": []})
    items.sort(key=lambda x: -x["at"])
    return items[:limit]


def class_overview(tenant_id: str, student_ids: list[str] | None = None, language: str = "de") -> dict[str, Any]:
    """Teacher view: which patterns hurt the whole class most."""
    params: list[Any] = [tenant_id, language]
    where = ""
    if student_ids:
        where = f" AND student_id IN ({','.join('?' * len(student_ids))})"
        params += student_ids
    rows = db.query(
        "SELECT category, COUNT(DISTINCT student_id) AS students, SUM(error_count) AS errors, AVG(mastery) AS avg_mastery "
        f"FROM skill_memory WHERE tenant_id=? AND language=? AND error_count>0{where} GROUP BY category ORDER BY errors DESC",
        params,
    )
    for r in rows:
        r["label"] = taxonomy.get(r["category"]).label
        r["avg_mastery"] = round(r["avg_mastery"] or 0, 3)
    students = db.query(
        f"SELECT student_id, AVG(mastery) AS avg_mastery, SUM(error_count) AS errors FROM skill_memory "
        f"WHERE tenant_id=? AND language=?{where} GROUP BY student_id ORDER BY avg_mastery ASC",
        params,
    )
    return {"patterns": rows, "students": students}
