"""Personal drills generated from the learner's own memory.

Priority of drill sources for each weak / due skill:
1. fix_your_sentence - the learner's OWN past mistake, to correct (most personal, most memorable)
2. bank            - curated items from the taxonomy
3. llm             - fresh items from the model (when a real LLM is active)"""
from __future__ import annotations

import difflib
import re
from typing import Any

from .. import db
from ..config import settings
from ..providers.llm import LLMRequest, complete_json, get_llm
from . import store, taxonomy


def _norm(text: str, case_sensitive: bool = False) -> str:
    text = text.strip()
    if not case_sensitive:
        text = text.lower()
    text = text.replace("ae", "ä").replace("oe", "ö").replace("ue", "ü") if not case_sensitive else text
    text = re.sub(r"[.!?,;:\"'„“”]", "", text)
    return re.sub(r"\s+", " ", text).strip()


def _insert(tenant_id, student_id, language, category, kind, prompt, accept, hint, explanation, origin=None) -> dict:
    drill_id = db.new_id("drl")
    db.execute(
        "INSERT INTO drills (id,tenant_id,student_id,language,category,kind,prompt,accept,hint,explanation,"
        "origin_error_id,created_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
        (drill_id, tenant_id, student_id, language, category, kind, prompt, db.dumps(list(accept)), hint,
         explanation, origin, db.now()),
    )
    return public(db.query_one("SELECT * FROM drills WHERE id=?", (drill_id,)))


def public(row: dict) -> dict:
    return {
        "id": row["id"], "category": row["category"], "label": taxonomy.get(row["category"]).label,
        "kind": row["kind"], "prompt": row["prompt"], "hint": row["hint"], "status": row["status"],
        "personal": row["kind"] == "fix_your_sentence",
    }


DRILL_SYSTEM = """Create {n} short German practice items at level {level} for this grammar point:
"{label}: {rule}". The learner recently wrote: "{example}".
Each item must have exactly one correct answer (or a short list of accepted answers).
Return JSON: {{"items":[{{"prompt":"<task with a gap ___ and options in brackets>","accept":["<answer>"],"hint":"<short hint>"}}]}}"""


async def generate(tenant_id: str, student_id: str, language: str = "de", n: int = 5, level: str = "A2") -> list[dict]:
    open_drills = db.query(
        "SELECT * FROM drills WHERE tenant_id=? AND student_id=? AND language=? AND status='open' ORDER BY created_at",
        (tenant_id, student_id, language),
    )
    if len(open_drills) >= n:
        return [public(d) for d in open_drills[:n]]

    prof = store.profile(tenant_id, student_id, language)
    targets = [s for s in prof["skills"] if s["status"] != "strong"]
    targets.sort(key=lambda s: (not s["due_for_review"], -s["priority"]))
    targets = targets[:3]
    created: list[dict] = [public(d) for d in open_drills]
    used_prompts = {r["prompt"] for r in db.query(
        "SELECT prompt FROM drills WHERE tenant_id=? AND student_id=? AND created_at>?",
        (tenant_id, student_id, db.now() - 3 * 86400))}

    per_skill = max(1, (n - len(created) + len(targets) - 1) // max(1, len(targets)))
    used_sentences = {r["original"] for r in db.query(
        "SELECT e.original FROM drills d JOIN learner_errors e ON e.id=d.origin_error_id "
        "WHERE d.tenant_id=? AND d.student_id=?", (tenant_id, student_id))}
    for skill in targets:
        cat = taxonomy.get(skill["category"])
        made = 0
        # 1. their own sentences
        errs = db.query(
            "SELECT e.* FROM learner_errors e WHERE e.tenant_id=? AND e.student_id=? AND e.category=? "
            "AND NOT EXISTS (SELECT 1 FROM drills d WHERE d.origin_error_id=e.id) ORDER BY e.created_at DESC LIMIT 2",
            (tenant_id, student_id, skill["category"]),
        )
        for e in errs:
            if made >= max(1, per_skill - 1) or len(created) >= n or e["original"] == e["corrected"] \
                    or e["original"] in used_sentences:
                continue
            used_sentences.add(e["original"])
            created.append(_insert(
                tenant_id, student_id, language, skill["category"], "fix_your_sentence",
                f'You wrote: "{e["original"]}" - write it correctly.', [e["corrected"]],
                cat.rule, e["explanation"], e["id"]))
            made += 1
        # 2. curated bank
        for item in cat.bank:
            if made >= per_skill or len(created) >= n:
                break
            if item.prompt in used_prompts:
                continue
            created.append(_insert(tenant_id, student_id, language, skill["category"], "bank",
                                   item.prompt, item.accept, item.hint, cat.rule))
            used_prompts.add(item.prompt)
            made += 1
        # 3. LLM-generated: disabled by default (AI-FR-07: generated content stays draft until a human approves)
        if made < per_skill and len(created) < n and get_llm().name != "offline" and settings.ai_generated_drills:
            example = skill["recent_examples"][0]["original"] if skill["recent_examples"] else cat.wrong
            data = await complete_json(LLMRequest(
                messages=[{"role": "user", "content": DRILL_SYSTEM.format(
                    n=per_skill - made, level=level, label=cat.label, rule=cat.rule, example=example)}],
                task="generate_drills", temperature=0.5, max_tokens=500,
                usage_ctx={"tenant_id": tenant_id, "user_id": student_id, "feature": "memory.drills"},
            ))
            for it in (data or {}).get("items", [])[: per_skill - made] if isinstance(data, dict) else []:
                accept = [a for a in it.get("accept", []) if isinstance(a, str) and a.strip()]
                if it.get("prompt") and accept and len(created) < n:
                    created.append(_insert(tenant_id, student_id, language, skill["category"], "llm",
                                           str(it["prompt"]), accept, str(it.get("hint", "")), cat.rule))
    return created[:n]


def check(tenant_id: str, student_id: str, drill_id: str, answer: str) -> dict[str, Any]:
    d = db.query_one("SELECT * FROM drills WHERE id=? AND tenant_id=? AND student_id=?",
                     (drill_id, tenant_id, student_id))
    if not d:
        raise KeyError(drill_id)
    if d["status"] != "open":
        return {"already_answered": True, "correct": bool(d["correct"]), "drill": public(d)}
    accept = db.loads(d["accept"], [])
    case_sensitive = d["category"] == "noun_capitalization"
    given = _norm(answer, case_sensitive)
    ok = any(_norm(a, case_sensitive) == given for a in accept)
    if not ok and d["kind"] == "fix_your_sentence" and accept:
        ok = difflib.SequenceMatcher(None, given, _norm(accept[0], case_sensitive)).ratio() >= 0.95
    db.execute("UPDATE drills SET status='answered', user_answer=?, correct=?, answered_at=? WHERE id=?",
               (answer, int(ok), db.now(), drill_id))
    if ok:
        store.record_drill_success(tenant_id=tenant_id, student_id=student_id, language=d["language"],
                                   category=d["category"])
    else:
        store.record_error(tenant_id=tenant_id, student_id=student_id, language=d["language"], category=d["category"],
                           original=answer, corrected=accept[0] if accept else "", explanation=d["explanation"] or "",
                           channel="drill", ref_id=drill_id, detector="drill")
    skill = db.query_one("SELECT mastery FROM skill_memory WHERE tenant_id=? AND student_id=? AND category=?",
                         (tenant_id, student_id, d["category"]))
    return {
        "correct": ok, "expected": accept[0] if accept else "", "explanation": d["explanation"],
        "mastery": round(skill["mastery"], 3) if skill else None, "drill": public({**d, "status": "answered"}),
    }
