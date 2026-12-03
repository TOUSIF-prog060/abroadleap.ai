"""Error extraction = rules (instant, offline) + LLM (deeper, background).

`analyse_now` runs before the tutor replies so the reply can recast the mistake immediately.
`deep_analyse` runs after the reply (only with a real LLM) and adds errors the rules can't see.
Both write into the same Learner Memory, tagged with the detector that found them."""
from __future__ import annotations

import logging
from dataclasses import dataclass, asdict

from ..providers.llm import LLMRequest, complete_json, get_llm
from . import rules_de, store, taxonomy

log = logging.getLogger("leaptutor.extractor")


@dataclass
class DetectedError:
    category: str
    label: str
    original: str
    corrected: str
    span: str
    fix: str
    explanation: str
    detector: str

    def as_dict(self) -> dict:
        return asdict(self)


def analyse_now(text: str, language: str) -> tuple[list[DetectedError], list[str], str]:
    """Returns (errors, categories_used_correctly, fully_corrected_text)."""
    if language != "de":
        return [], [], text
    findings = rules_de.detect(text)
    errors = [
        DetectedError(f.category, taxonomy.get(f.category).label, f.original, f.corrected, f.span, f.fix,
                      f.explanation, "rules")
        for f in findings if f.kind == "error"
    ]
    correct = sorted({f.category for f in findings if f.kind == "correct"})
    return errors, correct, rules_de.corrected_text(text)


def save_findings(
    *, tenant_id: str, student_id: str, language: str, errors: list[DetectedError], correct: list[str],
    channel: str, ref_id: str | None, at: float | None = None,
) -> list[str]:
    ids = []
    for e in errors:
        ids.append(store.record_error(
            tenant_id=tenant_id, student_id=student_id, language=language, category=e.category,
            original=e.original, corrected=e.corrected, explanation=e.explanation, channel=channel,
            ref_id=ref_id, detector=e.detector, span=e.span, fix=e.fix, at=at,
        ))
    for cat in correct:
        store.record_correct_use(tenant_id=tenant_id, student_id=student_id, language=language, category=cat,
                                 channel=channel)
    return ids


EXTRACT_SYSTEM = """You are a precise {language_name} teacher marking a {level} learner's message.
Find REAL grammar, word-order, case, article, conjugation or spelling mistakes only. Ignore style,
missing punctuation and English text. If the message is correct, return an empty list.
Never invent errors. Use only these categories:
{categories}
Return JSON: {{"errors":[{{"category":"<id>","wrong":"<exact words from the message>","fix":"<corrected words>",
"corrected_sentence":"<full corrected sentence>","explanation":"<one short sentence in English>"}}]}}
Max 3 errors."""


async def deep_analyse(
    *, text: str, language: str, level: str, already: list[DetectedError], usage_ctx: dict,
) -> list[DetectedError]:
    """LLM pass. Skipped in offline mode. Validates output so hallucinated errors are dropped."""
    if get_llm().name == "offline" or language != "de" or not rules_de.looks_german(text):
        return []
    req = LLMRequest(
        messages=[
            {"role": "system", "content": EXTRACT_SYSTEM.format(
                language_name="German", level=level, categories=taxonomy.ids_for_prompt())},
            {"role": "user", "content": text},
        ],
        task="extract_errors", temperature=0.0, max_tokens=400, usage_ctx={**usage_ctx, "feature": "memory.extract"},
    )
    try:
        data = await complete_json(req)
    except Exception as exc:
        log.warning("deep_analyse failed: %s", exc)
        return []
    items = (data or {}).get("errors", []) if isinstance(data, dict) else []
    known = {e.category for e in already}
    out: list[DetectedError] = []
    lowered = text.lower()
    for it in items[:3]:
        wrong = str(it.get("wrong", "")).strip()
        fix = str(it.get("fix", "")).strip()
        cat = str(it.get("category", "other")).strip()
        if not wrong or not fix or wrong.lower() == fix.lower() or wrong.lower() not in lowered:
            continue  # must quote the learner's real words, and must actually change something
        if cat not in taxonomy.CATEGORIES:
            cat = "other"
        if cat in known:
            continue  # rules already caught this pattern
        known.add(cat)
        out.append(DetectedError(cat, taxonomy.get(cat).label, text, str(it.get("corrected_sentence") or text),
                                 wrong, fix, str(it.get("explanation", ""))[:300], "llm"))
    return out
