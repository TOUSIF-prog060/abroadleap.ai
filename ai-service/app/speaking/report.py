"""Speaking report: real numbers from this session, not impressions.

Everything here is computed from what was recorded turn by turn:
- mistakes: the grammar slips the detector stored for each learner turn (learner_errors, ref_id = turn id)
- fluency: speaking time and response time measured by the client's voice detector (turn meta)
- German use: share of German vs English function words per turn
- goals / phrases: scene goals reached, phrases said correctly, pronunciation attempts and the sounds corrected
The overall score is a transparent weighted mix of those components; the weights are returned with it.
It is practice feedback, not an exam grade."""
from __future__ import annotations

import re
from collections import Counter
from typing import Any

from .. import db
from ..memory import store
from .scenarios import Scenario

WEIGHTS = {"accuracy": 0.35, "goals": 0.25, "fluency": 0.2, "german": 0.2}
_WORD = re.compile(r"[A-Za-zÄÖÜäöüß]+")


def _avg(xs: list[float]) -> float | None:
    return sum(xs) / len(xs) if xs else None


def _clamp(x: float) -> int:
    return int(round(max(0.0, min(100.0, x))))


def _fluency(wpm: float | None, response_s: float | None, avg_words: float) -> int:
    """100 at a natural pace (~90 words/min) and a quick answer (<= 2 s); falls to ~40 at long hesitations."""
    parts = []
    if wpm is not None:
        parts.append(min(100.0, wpm / 90 * 100))
    if response_s is not None:
        parts.append(100.0 if response_s <= 2 else max(40.0, 100 - (response_s - 2) * 10))
    if not parts:                                  # typed session: sentence length is the only signal
        parts.append(min(100.0, avg_words / 7 * 100))
    return _clamp(sum(parts) / len(parts))


def build(identity_tenant: str, student_id: str, s: dict[str, Any], sc: Scenario) -> dict[str, Any]:
    session_id = s["id"]
    goals = db.loads(s["goals_state"], {})
    turns = db.query("SELECT * FROM speaking_turns WHERE session_id=? ORDER BY created_at", (session_id,))
    learner = [t for t in turns if t["speaker"] == "learner"]
    for t in learner:
        t["meta"] = db.loads(t.get("meta"), {}) or {}
    ids = [t["id"] for t in learner]
    errors = db.query(
        f"SELECT ref_id, category, original, corrected, explanation FROM learner_errors WHERE tenant_id=? AND ref_id IN "
        f"({','.join('?' * len(ids))}) ORDER BY created_at", [identity_tenant, *ids],
    ) if ids else []
    errors = [e for e in errors if e["category"] != "noun_capitalization"]  # not audible in speech
    by_turn: dict[str, list[dict]] = {}
    for e in errors:
        by_turn.setdefault(e["ref_id"], []).append(e)

    # ---- volume and vocabulary
    words_per_turn = [len(_WORD.findall(t["text"])) for t in learner]
    words = sum(words_per_turn)
    vocab = {w.lower() for t in learner for w in _WORD.findall(t["text"])}
    avg_words = words / len(learner) if learner else 0.0

    # ---- fluency (client voice-detector timings)
    timed = [(t["meta"]["speech_ms"], n) for t, n in zip(learner, words_per_turn) if t["meta"].get("speech_ms")]
    speech_ms = sum(ms for ms, _ in timed)
    wpm = (sum(n for _, n in timed) / (speech_ms / 60000)) if speech_ms >= 1500 else None
    waits = [t["meta"]["wait_ms"] / 1000 for t in learner if t["meta"].get("wait_ms") is not None]
    response_s = _avg(waits)

    # ---- German use and help
    shares = [(t["meta"].get("german_share", 1.0), max(1, n)) for t, n in zip(learner, words_per_turn)]
    german_pct = _clamp(100 * sum(sh * n for sh, n in shares) / sum(n for _, n in shares)) if shares else 100
    english_turns = sum(1 for t in learner if t["meta"].get("english"))
    help_requests = sum(1 for t in learner if t["meta"].get("help"))

    # ---- mistakes
    error_free = sum(1 for t in learner if t["id"] not in by_turn)
    accuracy_pct = _clamp(100 * error_free / len(learner)) if learner else 0
    counts = Counter(e["category"] for e in errors)
    by_type = []
    for cat, n in counts.most_common():
        c = store.taxonomy.get(cat)
        ex = next(e for e in errors if e["category"] == cat)
        by_type.append({"category": cat, "label": c.label, "count": n, "rule": c.rule,
                        "example": {"you_said": ex["original"], "better": ex["corrected"]}})

    # ---- goals / phrases / pronunciation
    done = [g.text for g in sc.goals if goals.get(g.id)]
    missed_goals = [g for g in sc.goals if not goals.get(g.id)]
    pron = [t["meta"]["pron"] for t in learner if t["meta"].get("pron")]
    teacher_mode = sc.mode == "teacher"
    st = db.loads(s.get("state"), {}) or {}
    learned = st.get("learned", []) if teacher_mode else []
    review = []
    if teacher_mode:
        review = list(dict.fromkeys(p for p in [*st.get("review", []), *([st["target"]] if st.get("target") else [])]
                                    if p not in learned))
    sounds = Counter()
    sound_tip: dict[str, dict[str, str]] = {}
    for p in pron:
        for f in p.get("fixes", []):
            key = f["sound"] or f["word"]
            sounds[key] += 1
            sound_tip.setdefault(key, f)
    first_try = [p for p in pron if p.get("attempt") == 1]

    if teacher_mode:
        # questions are asked in English on purpose here, so "German" = how close the German attempts were
        accuracy = _clamp(100 * sum(1 for p in pron if p["passed"]) / len(pron)) if pron else 0
        goals_score = _clamp(100 * len(learned) / (len(learned) + len(review))) if (learned or review) else 0
        german = _clamp(sum(p.get("accuracy", 0) for p in pron) / len(pron)) if pron else 0
    else:
        accuracy = accuracy_pct
        goals_score = _clamp(100 * len(done) / len(sc.goals)) if sc.goals else min(100, len(learner) * 15)
        german = german_pct
    components = {"accuracy": accuracy, "goals": goals_score,
                  "fluency": _fluency(wpm, response_s, avg_words), "german": german}
    overall = _clamp(sum(components[k] * w for k, w in WEIGHTS.items())) if learner else None

    # ---- compare with the previous session of the same scene
    prev = db.query_one(
        "SELECT report FROM speaking_sessions WHERE tenant_id=? AND student_id=? AND scenario_id=? AND status='ended' "
        "AND id<>? AND report IS NOT NULL ORDER BY started_at DESC LIMIT 1",
        (identity_tenant, student_id, sc.id, session_id))
    prev_score = (db.loads(prev["report"], {}).get("score") or {}).get("overall") if prev else None

    # ---- what to fix next, most frequent first
    fix_next = [{"what": t["label"], "count": t["count"], "how": t["rule"],
                 "example": f'{t["example"]["you_said"]} → {t["example"]["better"]}'} for t in by_type[:3]]
    for key, n in sounds.most_common(3):
        f = sound_tip[key]
        fix_next.append({"what": f'Sound: {key}' if f["sound"] else f'Word: {key}', "count": n,
                         "how": f["tip"][:1].upper() + f["tip"][1:],
                         "example": f'you said "{f["heard"]}" for "{f["word"]}"' if f["heard"] else f["word"]})
    for g in missed_goals[:2]:
        fix_next.append({"what": f"Goal not reached: {g.text}", "count": 0, "how": f"Try saying: {g.say}",
                         "example": g.say})
    if english_turns:
        fix_next.append({"what": "Stay in German", "count": english_turns,
                         "how": "When a word is missing, describe it in simple German or ask: Wie sagt man ...?",
                         "example": "Wie sagt man 'bill' auf Deutsch?"})

    turn_review = []
    for t, n in zip(learner, words_per_turn):
        m = t["meta"]
        turn_review.append({
            "text": t["text"], "words": n,
            "mistakes": [{"you_said": e["original"], "better": e["corrected"], "why": e["explanation"],
                          "label": store.taxonomy.get(e["category"]).label} for e in by_turn.get(t["id"], [])],
            "goals": [g.text for g in sc.goals if g.id in (m.get("goals") or [])],
            "english": bool(m.get("english")), "help": bool(m.get("help")),
            "speech_s": round(m["speech_ms"] / 1000, 1) if m.get("speech_ms") else None,
            "pron": m.get("pron"),
        })

    metrics = {
        "mistakes": len(errors), "error_free_turns": error_free, "error_free_pct": accuracy_pct,
        "mistakes_per_100_words": round(100 * len(errors) / words, 1) if words else 0.0,
        "by_type": by_type,
        "words": words, "unique_words": len(vocab), "avg_words_per_turn": round(avg_words, 1),
        "longest_turn_words": max(words_per_turn, default=0),
        "speaking_time_s": round(speech_ms / 1000, 1) if speech_ms else None,
        "words_per_minute": round(wpm) if wpm else None,
        "avg_response_s": round(response_s, 1) if response_s is not None else None,
        "german_pct": german_pct, "english_turns": english_turns, "help_requests": help_requests,
        "goals_done": len(done), "goals_total": len(sc.goals),
    }
    if teacher_mode:
        metrics.update({
            "attempts": len(pron), "phrases_tried": len({p["target"] for p in pron}),
            "first_try_pct": _clamp(100 * sum(1 for p in first_try if p["passed"]) / len(first_try)) if first_try else None,
            "sounds_to_fix": [{"sound": k, "count": n, "tip": sound_tip[k]["tip"]} for k, n in sounds.most_common(5)],
        })
    return {
        "metrics": metrics,
        "score": {"overall": overall, "components": components, "weights": WEIGHTS,
                  "previous": prev_score, "delta": (overall - prev_score) if overall is not None and prev_score is not None else None,
                  "note": "Practice score from this session's recorded data (weights shown). Not an exam grade."},
        "fix_next": fix_next[:6],
        "turn_review": turn_review,
        "goals_completed": done, "goals_missed": [g.text for g in missed_goals],
        "phrases_learned": learned, "phrases_to_review": review,
        "corrections": [{"you_said": e["original"], "better": e["corrected"], "why": e["explanation"],
                         "label": store.taxonomy.get(e["category"]).label} for e in errors],
        "words_spoken": words, "learner_turns": len(learner),
    }
