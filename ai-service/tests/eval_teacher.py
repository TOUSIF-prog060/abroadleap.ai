"""Run the teacher corpus through the real speaking API (offline mode) and score it.

    python tests/eval_teacher.py            # summary + failures written to eval_teacher_failures.txt
    python tests/eval_teacher.py --show 40  # also print the first 40 failures"""
from __future__ import annotations

import json
import os
import re
import sys
import tempfile
import time
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE)); sys.path.insert(0, str(HERE.parent))
if "DB_PATH" not in os.environ or "pytest" not in sys.modules:
    os.environ["DB_PATH"] = os.path.join(tempfile.mkdtemp(), "eval.db")
os.environ.setdefault("LLM_PROVIDER", "offline"); os.environ.setdefault("EMBED_PROVIDER", "offline")
os.environ.setdefault("SEED_DEMO_DATA", "true")
os.environ.setdefault("STUDENT_DAILY_MESSAGE_LIMIT", "100000")  # the corpus is ~2,000 voice turns by one student

import teacher_corpus as corpus  # noqa: E402

H = {"X-Tenant-Id": "germanleap", "X-User-Id": "stu_eval", "X-User-Role": "student"}
CORRECTING = re.compile(r"^(Almost|Closer|I heard|That one is tricky)")


def fold(s: str) -> str:
    s = unicodedata.normalize("NFD", (s or "").lower().replace("ß", "ss"))
    s = "".join(c for c in s if unicodedata.category(c) != "Mn")
    return " ".join(re.findall(r"[a-z0-9*]+", s))


def accepted(practice: str | None, accept: list[str]) -> bool:
    if not practice:
        return False
    p = fold(practice)
    for a in accept:
        if a.endswith("*") or "*" in a:
            head, _, tail = fold(a).partition("*")
            if p.startswith(head.strip()) and p.endswith(tail.strip()):
                return True
        elif p == fold(a):
            return True
    return False


def turn(client, sid, text):
    fb, done = None, {}
    with client.stream("POST", f"/v1/speaking/sessions/{sid}/turns/stream", headers=H,
                       json={"text": text, "confidence": 0.85}) as r:
        name = None
        for line in r.iter_lines():
            if line.startswith("event:"):
                name = line[7:]
            elif line.startswith("data:"):
                data = json.loads(line[6:])
                if name == "feedback":
                    fb = data
                elif name == "done":
                    done = data
    return fb or {}, done


def run_case(client, c: corpus.Case) -> tuple[bool, str]:
    sid = client.post("/v1/speaking/sessions", headers=H, json={"scenario_id": "teacher"}).json()["session_id"]
    if c.kind == "teach":
        _, d = turn(client, sid, c.turns[0])
        ok = accepted(d.get("practice"), c.accept)
        return ok, f"practice={d.get('practice')!r} | {d.get('ai_text', '')[:140]}"
    if c.kind == "intent":
        _, d = turn(client, sid, c.turns[0])
        txt = (d.get("ai_text") or "").lower()
        ok = any(m in txt for m in c.accept)
        return ok, d.get("ai_text", "")[:160]
    # flows
    _, d1 = turn(client, sid, c.turns[0])
    target = d1.get("practice")
    if not target:
        return False, f"first turn taught nothing: {d1.get('ai_text', '')[:120]}"
    fb, d2 = turn(client, sid, c.turns[1])
    reply, practice = d2.get("ai_text", ""), d2.get("practice")
    pron = fb.get("pronunciation")
    counted = bool(pron and not pron.get("off_topic"))
    corr = bool(CORRECTING.search(reply))
    if c.check == "new_question":
        ok = bool(practice) and practice != target and not corr
    elif c.check == "repeat":
        ok = practice == target and not corr and not counted
    elif c.check == "skip":
        ok = practice != target and not corr
    elif c.check == "meaning":
        ok = not corr and ("mean" in reply.lower()) and not counted
    elif c.check == "struggle":
        ok = practice == target and not corr and not counted
    elif c.check == "ready":
        ok = practice == target and not corr and not counted
    else:
        ok = False
    return ok, f"target={target!r} -> practice={practice!r} counted={counted} | {reply[:150]}"


def main(show: int = 0, heldout: bool = False) -> float:
    from fastapi.testclient import TestClient
    from app.main import app

    if heldout:
        import teacher_heldout
        cases = teacher_heldout.build()
    else:
        cases = corpus.build()
    res = defaultdict(lambda: [0, 0]); fails = []
    t0 = time.time()
    with TestClient(app) as client:
        client.post("/v1/consents", headers=H, json={"type": "voice_processing", "version": "voice-2026-12"})
        for c in cases:
            ok, info = run_case(client, c)
            key = c.kind if c.kind != "flow" else f"flow:{c.check}"
            res[key][0] += ok; res[key][1] += 1
            if not ok:
                fails.append(f"[{key}] {c.turns} accept={c.accept[:3]}\n      -> {info}")
    total = sum(v[1] for v in res.values()); good = sum(v[0] for v in res.values())
    print(f"{total} cases in {time.time() - t0:.0f}s   overall {100 * good / total:.1f}%")
    for k, (g, n) in sorted(res.items()):
        print(f"  {k:20s} {g:4d}/{n:<4d} {100 * g / n:5.1f}%")
    Path(HERE / ("eval_teacher_heldout_failures.txt" if heldout else "eval_teacher_failures.txt")).write_text("\n".join(fails), encoding="utf-8")
    for f in fails[:show]:
        print(f)
    return good / total


if __name__ == "__main__":
    n = int(sys.argv[sys.argv.index("--show") + 1]) if "--show" in sys.argv else 0
    main(n, heldout="--heldout" in sys.argv)
