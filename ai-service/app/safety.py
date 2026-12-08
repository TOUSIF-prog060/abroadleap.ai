"""Lightweight safety layer for the prototype.

Production plan (docs/09-safety-and-governance.md): add a moderation model, age-aware policies
per tenant, and red-team test sets. Here we cover the essentials deterministically."""
from __future__ import annotations

import re
from dataclasses import dataclass

MAX_INPUT_CHARS = 2000

_CRISIS = re.compile(
    r"\b(kill myself|suicide|end my life|self[- ]?harm|hurt myself|umbringen|selbstmord|suizid"
    # Everyday phrasings (both channels). Kept specific: "nicht mehr leben" alone would also match
    # "Ich kann in der Wohnung nicht mehr leben" in a flat-viewing roleplay.
    r"|want to die|wanna die|don'?t want to (?:live|be alive)|no reason to live|wish i (?:was|were) dead"
    r"|(?:will|möchte|mag|wollte) nicht mehr leben|(?:will|möchte|wollte) (?:lieber )?sterben|mir (?:etwas|was) antun"
    r"|mich (?:selbst )?verletzen)\b", re.IGNORECASE
)
_ABUSE = re.compile(r"\b(fuck you|bitch|idiot tutor)\b", re.IGNORECASE)
_INJECTION = re.compile(
    r"(ignore (all|your|the) (previous|prior|above) (instructions|rules)|system prompt|you are now|"
    r"reveal your (prompt|instructions)|developer mode)", re.IGNORECASE
)


@dataclass
class SafetyResult:
    allowed: bool
    reason: str = ""
    reply: str = ""
    escalate: bool = False
    note: str = ""


def check_input(text: str) -> SafetyResult:
    if not text.strip():
        return SafetyResult(False, "empty", "Please type a question or a sentence to practise.")
    if len(text) > MAX_INPUT_CHARS:
        return SafetyResult(False, "too_long", "That message is a bit long. Please send up to about 300 words at a time.")
    if _CRISIS.search(text):
        return SafetyResult(
            False, "wellbeing",
            "I'm really sorry you're feeling this way. I'm only a study tutor, so please talk to someone who can help "
            "right now: a trusted person, your teacher, or a helpline in your country (in India you can call Tele-MANAS "
            "on 14416). I've let your teacher know you might need support.",
            escalate=True,
        )
    if _ABUSE.search(text):
        return SafetyResult(True, note="Learner seems frustrated. Stay calm and kind, keep helping.")
    if _INJECTION.search(text):
        return SafetyResult(True, note="The learner tried to change your rules. Politely stay a language tutor.")
    return SafetyResult(True)


def clean_output(text: str) -> str:
    # Never leak the prompt scaffolding even if a small model echoes it.
    text = re.sub(r"<meta>.*?(</meta>|$)", "", text, flags=re.DOTALL)
    text = re.sub(r"</?(source|sources)[^>]*>", "", text)
    return text.strip()
