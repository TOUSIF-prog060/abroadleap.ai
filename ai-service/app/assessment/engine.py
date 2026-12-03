"""Practice tests: adaptive (from Learner Memory), per lesson, or a level check.

Grading is deterministic (no model call), so a whole test is graded in a few milliseconds.
Every answer updates Learner Memory (channel = "test"): wrong answers are recorded as evidence,
right answers raise mastery. The result shows the mastery change per pattern."""
from __future__ import annotations

import random
from typing import Any

from fastapi import HTTPException

from .. import db
from ..memory import drills, store, taxonomy
from ..security import Identity
from .bank import BY_ID, LESSONS, QUESTIONS, Question


def catalogue(identity: Identity) -> dict[str, Any]:
    prof = store.profile(identity.tenant_id, identity.user_id)
    weak = [s["label"] for s in prof["skills"] if s["status"] != "strong"][:3]
    return {
        "adaptive": {"title": "My adaptive test", "questions": 8,
                     "description": ("Built from your Error DNA: " + ", ".join(weak)) if weak
                     else "Mixed questions. Your memory will shape the next one."},
        "level": [{"level": lv, "title": f"Level check {lv}", "questions": 10} for lv in ("A1", "A2")],
        "lessons": [{"lesson": k, "title": f"{k} · {v}", "questions": sum(1 for q in QUESTIONS if q.lesson == k)}
                    for k, v in LESSONS.items()],
    }


def _pick(identity: Identity, kind: str, lesson: str | None, level: str | None) -> tuple[str, list[Question]]:
    rnd = random.Random()
    if kind == "lesson":
        qs = [q for q in QUESTIONS if q.lesson == lesson]
        if not qs:
            raise HTTPException(404, "Unknown lesson")
        return f"Lesson test {lesson} · {LESSONS.get(lesson, '')}", qs
    if kind == "level":
        pool = [q for q in QUESTIONS if q.level == (level or "A1")]
        rnd.shuffle(pool)
        return f"Level check {level or 'A1'}", pool[:10]
    # adaptive: weakest / due patterns first, avoid questions answered correctly in the last 3 days
    prof = store.profile(identity.tenant_id, identity.user_id)
    order = [s["category"] for s in sorted(prof["skills"], key=lambda s: (not s["due_for_review"], -s["priority"]))
             if s["status"] != "strong"]
    recent_ok = set()
    for a in db.query("SELECT result FROM assessment_attempts WHERE tenant_id=? AND student_id=? AND submitted_at>?",
                      (identity.tenant_id, identity.user_id, db.now() - 3 * 86400)):
        for r in (db.loads(a["result"], {}) or {}).get("questions", []):
            if r.get("correct"):
                recent_ok.add(r["id"])
    chosen: list[Question] = []
    for cat in order:  # up to 3 per weak pattern
        cands = [q for q in QUESTIONS if q.category == cat and q.id not in recent_ok]
        rnd.shuffle(cands)
        chosen += cands[:3]
        if len(chosen) >= 8:
            break
    rest = [q for q in QUESTIONS if q not in chosen and q.id not in recent_ok]
    rnd.shuffle(rest)
    chosen += rest[: max(0, 8 - len(chosen))]
    return "Adaptive test (from your Learner Memory)", chosen[:8]


def start(identity: Identity, kind: str, lesson: str | None = None, level: str | None = None) -> dict[str, Any]:
    if kind not in ("adaptive", "lesson", "level"):
        raise HTTPException(400, "kind must be adaptive, lesson or level")
    title, qs = _pick(identity, kind, lesson, level)
    attempt_id = db.new_id("att")
    db.execute(
        "INSERT INTO assessment_attempts (id,tenant_id,student_id,kind,title,question_ids,max_score,started_at) "
        "VALUES (?,?,?,?,?,?,?,?)",
        (attempt_id, identity.tenant_id, identity.user_id, kind, title, db.dumps([q.id for q in qs]), len(qs),
         db.now()),
    )
    return {"attempt_id": attempt_id, "title": title, "kind": kind,
            "questions": [{**q.public(), "label": taxonomy.get(q.category).label} for q in qs]}


def _is_correct(q: Question, answer: str) -> bool:
    case = q.category == "noun_capitalization"
    given = drills._norm(answer or "", case)
    if q.kind == "mcq":
        return any(drills._norm(a, case) == given for a in q.accept)
    return any(drills._norm(a, case) == given for a in q.accept)


def _as_sentence(q: Question, answer: str) -> str:
    """Turn an answer into the sentence the learner effectively wrote (for memory examples)."""
    if "___" in q.prompt and q.prompt.count("___") == 1:
        base = q.prompt.split("(")[0].strip() if q.prompt.rstrip().endswith(")") else q.prompt
        return base.replace("___", answer, 1)
    return answer


def submit(identity: Identity, attempt_id: str, answers: dict[str, str]) -> dict[str, Any]:
    a = db.query_one("SELECT * FROM assessment_attempts WHERE id=? AND tenant_id=? AND student_id=?",
                     (attempt_id, identity.tenant_id, identity.user_id))
    if not a:
        raise HTTPException(404, "Attempt not found")
    if a["submitted_at"]:
        return db.loads(a["result"])
    ids = db.loads(a["question_ids"], [])
    before = {s["category"]: s["mastery"] for s in store.profile(identity.tenant_id, identity.user_id)["skills"]}
    results, per_cat = [], {}
    for qid in ids:
        q = BY_ID[qid]
        given = (answers.get(qid) or "").strip()
        ok = bool(given) and _is_correct(q, given)
        results.append({"id": qid, "prompt": q.prompt, "your_answer": given, "correct": ok,
                        "expected": q.accept[0], "explanation": q.explanation, "category": q.category,
                        "label": taxonomy.get(q.category).label})
        c = per_cat.setdefault(q.category, {"category": q.category, "label": taxonomy.get(q.category).label,
                                            "correct": 0, "total": 0})
        c["total"] += 1
        if ok:
            c["correct"] += 1
            store.record_test_success(tenant_id=identity.tenant_id, student_id=identity.user_id, language="de",
                                      category=q.category)
        elif given:  # blank answers are skipped, not counted as evidence
            store.record_error(tenant_id=identity.tenant_id, student_id=identity.user_id, language="de",
                               category=q.category, original=_as_sentence(q, given),
                               corrected=_as_sentence(q, q.accept[0]),
                               explanation=q.explanation, channel="test", ref_id=attempt_id, detector="test",
                               span=given, fix=q.accept[0])
    after = {s["category"]: s["mastery"] for s in store.profile(identity.tenant_id, identity.user_id)["skills"]}
    for c in per_cat.values():
        c["mastery_before"] = round(before.get(c["category"], 0.5), 3)
        c["mastery_after"] = round(after.get(c["category"], 0.5), 3)
    score = sum(1 for r in results if r["correct"])
    pct = round(100 * score / len(results)) if results else 0
    verdict = ("Strong. You're ready for the next level of practice." if pct >= 80 else
               "Good progress. Review the patterns below." if pct >= 50 else
               "Keep practising. Your drills now focus on these patterns.")
    result = {"attempt_id": attempt_id, "title": a["title"], "score": score, "max_score": len(results),
              "percent": pct, "verdict": verdict, "questions": results,
              "categories": sorted(per_cat.values(), key=lambda c: c["correct"] / c["total"]),
              "note": "Practice result. Indicative only, not an official exam score."}
    db.execute("UPDATE assessment_attempts SET answers=?, score=?, result=?, submitted_at=? WHERE id=?",
               (db.dumps(answers), score, db.dumps(result), db.now(), attempt_id))
    return result


def history(identity: Identity, limit: int = 10) -> list[dict[str, Any]]:
    return db.query("SELECT id, title, kind, score, max_score, submitted_at FROM assessment_attempts "
                    "WHERE tenant_id=? AND student_id=? AND submitted_at IS NOT NULL ORDER BY submitted_at DESC LIMIT ?",
                    (identity.tenant_id, identity.user_id, limit))
