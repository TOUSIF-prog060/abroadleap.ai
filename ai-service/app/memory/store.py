"""Learner Memory store: evidence (learner_errors) + per-skill state (skill_memory = "Error DNA").

Mastery model (simple, explainable, tunable - see docs/06-learner-memory.md):
* new skill starts at 0.50
* error (any channel)        -> mastery -= 0.12 (floor 0.05), review due now, interval reset to 1 day
* correct use in chat/voice  -> mastery += 0.08 * (1 - mastery)
* correct drill answer       -> mastery += 0.20 * (1 - mastery), interval *= 2.5 (max 30 days)
Status: < 0.40 needs work | < 0.75 improving | >= 0.75 strong"""
from __future__ import annotations

import math
from typing import Any

from .. import db
from . import taxonomy

DAY = 86400.0


def _ensure(tenant_id: str, student_id: str, language: str, category: str) -> dict[str, Any]:
    row = db.query_one(
        "SELECT * FROM skill_memory WHERE tenant_id=? AND student_id=? AND language=? AND category=?",
        (tenant_id, student_id, language, category),
    )
    if row:
        return row
    db.execute(
        "INSERT INTO skill_memory (tenant_id,student_id,language,category,next_review_at) VALUES (?,?,?,?,?)",
        (tenant_id, student_id, language, category, db.now()),
    )
    return db.query_one(
        "SELECT * FROM skill_memory WHERE tenant_id=? AND student_id=? AND language=? AND category=?",
        (tenant_id, student_id, language, category),
    )


def record_error(
    *, tenant_id: str, student_id: str, language: str, category: str, original: str, corrected: str,
    explanation: str, channel: str, ref_id: str | None, detector: str, at: float | None = None,
    span: str | None = None, fix: str | None = None,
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
    db.execute(
        "UPDATE skill_memory SET error_count=error_count+1, mastery=?, interval_days=1, next_review_at=?, "
        "last_error_at=? WHERE tenant_id=? AND student_id=? AND language=? AND category=?",
        (max(0.05, s["mastery"] - 0.12), at, at, tenant_id, student_id, language, category),
    )
    return err_id


def record_correct_use(*, tenant_id: str, student_id: str, language: str, category: str, strength: float = 0.08) -> None:
    s = _ensure(tenant_id, student_id, language, category)
    db.execute(
        "UPDATE skill_memory SET correct_count=correct_count+1, mastery=?, last_correct_at=? "
        "WHERE tenant_id=? AND student_id=? AND language=? AND category=?",
        (s["mastery"] + strength * (1 - s["mastery"]), db.now(), tenant_id, student_id, language, category),
    )


def record_drill_success(*, tenant_id: str, student_id: str, language: str, category: str) -> None:
    s = _ensure(tenant_id, student_id, language, category)
    interval = min(30.0, s["interval_days"] * 2.5)
    db.execute(
        "UPDATE skill_memory SET correct_count=correct_count+1, mastery=?, interval_days=?, next_review_at=?, "
        "last_correct_at=? WHERE tenant_id=? AND student_id=? AND language=? AND category=?",
        (s["mastery"] + 0.2 * (1 - s["mastery"]), interval, db.now() + interval * DAY, db.now(),
         tenant_id, student_id, language, category),
    )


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
    """The Error DNA: everything the UI and the tutor need to know about this learner."""
    now = db.now()
    rows = db.query(
        "SELECT * FROM skill_memory WHERE tenant_id=? AND student_id=? AND language=?",
        (tenant_id, student_id, language),
    )
    skills = []
    for r in rows:
        cat = taxonomy.get(r["category"])
        examples = db.query(
            "SELECT original, corrected, span, fix, explanation, channel, created_at FROM learner_errors "
            "WHERE tenant_id=? AND student_id=? AND language=? AND category=? ORDER BY created_at DESC LIMIT 3",
            (tenant_id, student_id, language, r["category"]),
        )
        recent = db.query_one(
            "SELECT COUNT(*) AS n FROM learner_errors WHERE tenant_id=? AND student_id=? AND category=? AND created_at>?",
            (tenant_id, student_id, r["category"], now - 7 * DAY),
        )["n"]
        previous = db.query_one(
            "SELECT COUNT(*) AS n FROM learner_errors WHERE tenant_id=? AND student_id=? AND category=? "
            "AND created_at<=? AND created_at>?",
            (tenant_id, student_id, r["category"], now - 7 * DAY, now - 14 * DAY),
        )["n"]
        channels = sorted({e["channel"] for e in db.query(
            "SELECT DISTINCT channel FROM learner_errors WHERE tenant_id=? AND student_id=? AND category=?",
            (tenant_id, student_id, r["category"]))})
        skills.append({
            "category": r["category"], "label": cat.label, "rule": cat.rule,
            "example_wrong": cat.wrong, "example_right": cat.right,
            "mastery": round(r["mastery"], 3), "status": _status(r["mastery"], r["error_count"]),
            "error_count": r["error_count"], "correct_count": r["correct_count"],
            "errors_last_7d": recent, "errors_prev_7d": previous,
            "trend": "better" if recent < previous else "worse" if recent > previous else "steady",
            "seen_in": channels,
            "due_for_review": r["error_count"] > 0 and r["next_review_at"] <= now,
            "next_review_at": r["next_review_at"],
            "priority": round(_priority(r, now), 3),
            "recent_examples": examples,
        })
    skills.sort(key=lambda s: -s["priority"])
    totals = db.query_one(
        "SELECT COUNT(*) AS n, COUNT(DISTINCT category) AS c FROM learner_errors WHERE tenant_id=? AND student_id=? AND language=?",
        (tenant_id, student_id, language),
    )
    focus = [s for s in skills if s["status"] != "strong"][:3]
    headline = None
    if focus:
        top = focus[0]
        where = " and ".join(top["seen_in"]) if top["seen_in"] else "practice"
        headline = (f"#1 pattern to fix: {top['label']} - {top['error_count']} slip(s) across {where}. "
                    f"Mastery {int(top['mastery'] * 100)}%.")
    return {
        "student_id": student_id, "language": language,
        "headline": headline,
        "total_errors": totals["n"], "skills_tracked": len(skills),
        "focus": [s["category"] for s in focus],
        "due_count": sum(1 for s in skills if s["due_for_review"] and s["status"] != "strong"),
        "skills": skills,
    }


def memory_brief_for_prompt(tenant_id: str, student_id: str, language: str = "de", limit: int = 3) -> str:
    """Compact, tutor-facing summary injected into every tutor / speaking prompt."""
    p = profile(tenant_id, student_id, language)
    lines = []
    for s in [s for s in p["skills"] if s["status"] != "strong"][:limit]:
        ex = s["recent_examples"][0] if s["recent_examples"] else None
        example = f' e.g. said "{ex["original"]}" (correct: "{ex["corrected"]}")' if ex else ""
        lines.append(f"- {s['label']} (mastery {int(s['mastery'] * 100)}%, {s['error_count']} errors){example}")
    strong = [s["label"] for s in p["skills"] if s["status"] == "strong"][:3]
    if strong:
        lines.append(f"- Now strong at: {', '.join(strong)} (praise if used correctly)")
    return "\n".join(lines) if lines else "- No history yet. Observe and be encouraging."


def timeline(tenant_id: str, student_id: str, limit: int = 30) -> list[dict[str, Any]]:
    rows = db.query(
        "SELECT id, category, original, corrected, span, fix, explanation, channel, detector, created_at FROM learner_errors "
        "WHERE tenant_id=? AND student_id=? ORDER BY created_at DESC LIMIT ?",
        (tenant_id, student_id, limit),
    )
    for r in rows:
        r["label"] = taxonomy.get(r["category"]).label
    return rows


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
