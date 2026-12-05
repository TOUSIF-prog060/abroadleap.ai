"""Pronunciation engine: what did the learner actually say, and which sound needs fixing?

Browser speech recognition returns words, not sounds, and it is noisy: it splits or joins words ("Ent schuldigung"),
writes numbers as digits, drops umlauts, and hears a slightly-off German word as a near spelling ("Kaffe", "ish").
So we compare the target phrase with the transcript the way a teacher listens:

1. normalise (case, punctuation, digits -> German number words, umlaut folding)
2. align words with dynamic programming, allowing one-to-two splits/joins
3. score each word pair by spelling similarity plus a German phonetic code (Kölner Phonetik), so words that
   *sound* the same count as correct even when recognition spells them differently
4. try every recognition alternative the browser offers and keep the best hearing
5. for every word that is not right, diagnose the sound (ch said as sh/k, ü as u, ei/ie swapped, w as English w,
   final -e dropped, ...) and produce a concrete correction: what you said, how it should sound, one tip

Status per word: "ok" (correct), "close" (recognisable but a sound was off -> correct it), "missed" (not heard).
"""
from __future__ import annotations

import difflib
import re
import unicodedata
from dataclasses import dataclass
from typing import Any

OK, CLOSE = 0.8, 0.55          # similarity thresholds
_NUM = {"0": "null", "1": "eins", "2": "zwei", "3": "drei", "4": "vier", "5": "fünf", "6": "sechs", "7": "sieben",
        "8": "acht", "9": "neun", "10": "zehn", "11": "elf", "12": "zwölf", "20": "zwanzig", "100": "hundert"}
_WORD_RE = re.compile(r"[0-9]+|[a-zäöüß]+(?:'[a-z]+)?")


def words(text: str) -> list[str]:
    out = []
    for w in _WORD_RE.findall(unicodedata.normalize("NFC", text.lower())):
        out.append(_NUM.get(w, w))
    return out


def fold(w: str) -> str:
    """Spelling-insensitive form: umlauts and ß folded, apostrophes dropped."""
    return (w.replace("ä", "ae").replace("ö", "oe").replace("ü", "ue").replace("ß", "ss").replace("'", ""))


# ---------------------------------------------------------------------------------------- Kölner Phonetik

def cologne(word: str) -> str:
    """German phonetic code: words that sound alike get the same digits (vowels collapse to one class)."""
    w = re.sub(r"[^a-z]", "", word.lower().replace("ä", "a").replace("ö", "o").replace("ü", "u").replace("ß", "s"))
    codes: list[str] = []
    for i, c in enumerate(w):
        prev = w[i - 1] if i else ""
        nxt = w[i + 1] if i + 1 < len(w) else ""
        if c in "aeijouy":
            code = "0"
        elif c == "h":
            code = ""
        elif c == "b":
            code = "1"
        elif c == "p":
            code = "3" if nxt == "h" else "1"
        elif c in "dt":
            code = "8" if nxt in ("c", "s", "z") and nxt else "2"
        elif c in "fvw":
            code = "3"
        elif c in "gkq":
            code = "4"
        elif c == "c":
            if i == 0:
                code = "4" if nxt in tuple("ahkloqrux") and nxt else "8"
            else:
                code = "8" if prev in ("s", "z") or nxt not in tuple("ahkoqux") or not nxt else "4"
        elif c == "x":
            code = "8" if prev in ("c", "k", "q") else "48"
        elif c == "l":
            code = "5"
        elif c in "mn":
            code = "6"
        elif c == "r":
            code = "7"
        elif c in "sz":
            code = "8"
        else:
            code = ""
        codes.append(code)
    s = "".join(codes)
    collapsed = "".join(ch for i, ch in enumerate(s) if i == 0 or ch != s[i - 1])
    return collapsed[:1] + collapsed[1:].replace("0", "") if collapsed else ""


def similarity(target: str, heard: str) -> float:
    ft, fh = fold(target), fold(heard)
    if ft == fh:
        return 1.0
    r = difflib.SequenceMatcher(None, ft, fh).ratio()
    if cologne(target) == cologne(heard) and cologne(target):
        # same consonant skeleton in German: spelling noise ("Kaffe", "mude") is fine, a different vowel
        # ("hello" for "Hallo") is a real pronunciation slip to correct
        if r >= 0.85:
            return max(r, 0.85)
        vowels = lambda s: re.sub(r"[^aeiouy]", "", s)  # noqa: E731
        return 0.7 if vowels(ft) != vowels(fh) else 0.82
    return r


# ---------------------------------------------------------------------------------------- alignment

@dataclass
class _Pair:
    t: int        # index of first target word
    tn: int       # number of target words (1 or 2)
    heard: str    # heard word(s), "" if missed
    sim: float


def _align(tw: list[str], hw: list[str]) -> list[_Pair]:
    """Best monotone alignment of target words to heard words. Allows target word <-> two heard words joined
    ("ent schuldigung") and two target words <-> one heard word ("gutenmorgen")."""
    n, m = len(tw), len(hw)
    NEG = -1.0
    best = [[NEG] * (m + 1) for _ in range(n + 1)]
    back: list[list[Any]] = [[None] * (m + 1) for _ in range(n + 1)]
    best[0] = [0.0] * (m + 1)                          # extra heard words before the phrase cost nothing
    for i in range(n + 1):
        for j in range(m + 1):
            cur = best[i][j]
            if cur == NEG:
                continue

            def relax(ni: int, nj: int, gain: float, step: Any) -> None:
                if ni <= n and nj <= m and cur + gain > best[ni][nj]:
                    best[ni][nj] = cur + gain
                    back[ni][nj] = (i, j, step)

            relax(i, j + 1, 0.0, None)                                       # extra heard word
            relax(i + 1, j, 0.0, ("miss",))                                  # target word not heard
            if i < n and j < m:
                s = similarity(tw[i], hw[j])
                if s >= 0.4:
                    relax(i + 1, j + 1, s, ("pair", 1, hw[j], s))
                if j + 1 < m:
                    s2 = similarity(tw[i], hw[j] + hw[j + 1])
                    if s2 >= OK:
                        relax(i + 1, j + 2, s2 + 0.01, ("pair", 1, hw[j] + " " + hw[j + 1], s2))
                if i + 1 < n:
                    s3 = similarity(tw[i] + tw[i + 1], hw[j])
                    if s3 >= OK:
                        relax(i + 2, j + 1, 2 * s3 + 0.01, ("pair", 2, hw[j], s3))
    # trailing extra heard words are free: take the best end column
    j = max(range(m + 1), key=lambda k: best[n][k])
    i, out = n, []
    while i > 0 or j > 0:
        bi, bj, step = back[i][j] if back[i][j] else (i, j - 1, None)
        if step and step[0] == "miss":
            out.append(_Pair(bi, 1, "", 0.0))
        elif step and step[0] == "pair":
            out.append(_Pair(bi, step[1], step[2], step[3]))
        if (bi, bj) == (i, j):
            break
        i, j = bi, bj
    return sorted(out, key=lambda p: p.t)


# ---------------------------------------------------------------------------------------- diagnosis

# (target spelling, what learners typically say instead -> heard spelling hint, issue, tip)
_SOUNDS: list[tuple[str, tuple[str, ...], str, str]] = [
    ("sch", (), "sch", "sch is like the English sh, with rounded lips"),
    ("ch", ("sh", "sch", "k", "ck", "c", "g"), "ch",
     "CH"),
    ("ü", ("u", "ue", "i", "ie", "oo"), "ü", "for ü, say 'ee' and round your lips as if you were saying 'oo'"),
    ("ö", ("o", "oe", "e", "u"), "ö", "for ö, say 'ay' and round your lips"),
    ("ä", ("a", "e"), "ä", "ä sounds like the e in 'bed'"),
    ("ei", ("ie", "i", "e", "ee", "ay"), "ei", "ei always sounds like the English word 'eye'"),
    ("ie", ("ei", "i", "e"), "ie", "ie is a long 'ee', as in 'see'"),
    ("eu", ("e", "u", "o", "oi"), "eu", "eu sounds like 'oy' in 'boy'"),
    ("äu", ("a", "u", "au"), "äu", "äu sounds like 'oy' in 'boy'"),
    ("au", ("o", "a", "u"), "au", "au sounds like 'ow' in 'how'"),
    ("z", ("s", "ss"), "z", "the German z is 'ts', like at the end of 'cats'"),
    ("w", ("u", "v", "wh"), "w", "the German w sounds like an English v"),
    ("v", ("w",), "v", "v in German words usually sounds like an English f"),
    ("sp", ("s",), "sp", "at the start of a word, sp is said 'shp'"),
    ("st", ("s",), "st", "at the start of a word, st is said 'sht'"),
    ("j", ("g", "dj"), "j", "the German j sounds like the English y in 'yes'"),
    ("r", ("", "w", "l"), "r", "the German r comes from the back of the throat, almost like a soft gargle"),
    ("a", ("o", "e", "u"), "a", "the German a is an open 'ah', like in 'father'"),
    ("o", ("a", "u"), "o", "the German o is round and pure, like 'oh' without the w at the end"),
    ("u", ("o", "a"), "u", "the German u is a pure 'oo', like in 'moon'"),
    ("e", ("a", "i"), "e", "the German e is clear, like 'ay' without the y"),
]


def diagnose(target: str, heard: str) -> dict[str, str]:
    """One concrete correction for a word: which sound, what we heard, and a tip."""
    t, h = target.lower(), heard.lower().replace(" ", "")
    if not h:
        return {"word": target, "heard": "", "sound": "",
                "tip": f'I didn\'t hear "{target}" at all. Say every word, even the short ones, a bit louder.'}
    if t.endswith("e") and not h.endswith(("e", "er", "a")) and fold(t[:-1]) == fold(h)[: len(fold(t)) - 1]:
        return {"word": target, "heard": heard, "sound": "final e",
                "tip": f'don\'t drop the last e in "{target}": it is a short "uh" sound'}
    if t.endswith("e") and h.endswith(("er", "a")) and len(h) >= len(t):
        return {"word": target, "heard": heard, "sound": "final e",
                "tip": f'the last e in "{target}" is a short, relaxed "uh", not "er"'}
    sm = difflib.SequenceMatcher(None, t, h)
    for op, a1, a2, b1, b2 in sm.get_opcodes():
        if op == "equal":
            continue
        tseg, hseg = t[max(0, a1 - 2):a2 + 2], h[max(0, b1 - 1):b2 + 1]
        for spelling, typical, sound, tip in _SOUNDS:
            k = tseg.find(spelling)
            if k < 0:
                continue
            # the differing part must overlap this sound in the target word
            start = max(0, a1 - 2) + k
            if start + len(spelling) <= a1 or start >= max(a2, a1 + 1):
                continue
            if spelling in ("sp", "st") and start != 0:
                continue
            if typical and hseg and not any(x and x in hseg for x in typical) and op == "replace":
                continue
            if tip == "CH":
                back = t[start - 1:start] in ("a", "o", "u") or t[start - 2:start] == "au"
                tip = ("this ch is a light scrape at the back of the throat, like clearing it softly, never a k"
                       if back else "this ch is a soft hiss: smile, say 'ee', then breathe out hard. Not 'sh', not 'k'")
            return {"word": target, "heard": heard, "sound": sound, "tip": tip}
    return {"word": target, "heard": heard, "sound": "",
            "tip": f'say "{target}" slowly, one syllable at a time, then a little faster'}


# ---------------------------------------------------------------------------------------- the check

def _check_one(target: str, heard: str) -> dict[str, Any]:
    tw, hw = words(target), words(heard)
    pairs = {p.t: p for p in _align(tw, hw)}
    out, i = [], 0
    while i < len(tw):
        p = pairs.get(i)
        sim, hrd, span = (p.sim, p.heard, p.tn) if p else (0.0, "", 1)
        status = "ok" if sim >= OK else "close" if sim >= CLOSE else "missed"
        for k in range(span):
            out.append({"word": tw[i + k], "heard": hrd, "status": status, "ok": status == "ok",
                        "similarity": round(sim, 2)})
        i += span
    total = sum(1.0 if w["status"] == "ok" else 0.5 if w["status"] == "close" else 0 for w in out)
    return {"words": out, "heard": heard, "raw": total / len(tw) if tw else 0.0}


def check(target: str, heard: str, confidence: float | None,
          alternatives: list[str] | None = None) -> dict[str, Any]:
    """Compare the target phrase with the best of the recognition hypotheses."""
    hyps = [heard, *[a for a in (alternatives or []) if a and a.strip() and a != heard]][:6]
    results = [_check_one(target, h) for h in hyps]
    best = max(results, key=lambda r: r["raw"])
    out = best["words"]
    accuracy = round(100 * best["raw"])
    score = round(accuracy * (0.7 + 0.3 * (confidence if confidence else 0.8)))
    corrections = []
    for w in out:
        if w["status"] != "ok" or (w["heard"] and fold(w["heard"].replace(" ", "")) != fold(w["word"])
                                   and w["similarity"] < 0.9):
            if not any(c["word"] == w["word"] for c in corrections):
                corrections.append(diagnose(w["word"], w["heard"]))
    missed = [w["word"] for w in out if w["status"] != "ok"]
    return {
        "score": score, "word_accuracy": accuracy, "words": out, "heard": best["heard"],
        "corrections": corrections[:3],
        "tip": "Perfect! Try a little faster." if not missed else
        (corrections[0]["tip"][0].upper() + corrections[0]["tip"][1:] + "." if corrections else
         f"Practise these words: {', '.join(missed[:4])}"),
        "note": "Practice score from browser speech recognition (word and sound level, not an exam score).",
    }
