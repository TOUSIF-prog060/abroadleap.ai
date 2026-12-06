"""Roleplay understanding: what did the learner mean, and what should the partner say next?

Speech recognition text is messy: no question marks, numbers as words or digits, umlauts sometimes missing (typed
input), and the first hypothesis is not always the right one. This module
- normalises the text (umlaut folding, number words -> digits) before matching scene goals,
- checks every recognition alternative and keeps the one that makes most sense (most goals, fewest grammar slips),
- detects conversational intents: question, "please repeat / slower", English, "I don't know", greeting, thanks, bye,
- runs the offline dialogue: reacts to what was said, recasts mistakes, helps when the learner is stuck by offering
  a phrase to say, and moves the scene forward. A real LLM gets the same signals in its prompt.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from functools import lru_cache
from typing import Any

from ..memory import extractor
from .scenarios import FREE_TALK_QUESTIONS, QUESTION, Goal, Scenario

_FOLD = str.maketrans({"ä": "a", "ö": "o", "ü": "u", "ß": "ss", "Ä": "a", "Ö": "o", "Ü": "u"})
_NUMS = {"null": 0, "eins": 1, "ein": 1, "eine": 1, "zwei": 2, "zwo": 2, "drei": 3, "vier": 4, "funf": 5, "sechs": 6,
         "sieben": 7, "acht": 8, "neun": 9, "zehn": 10, "elf": 11, "zwolf": 12, "dreizehn": 13, "vierzehn": 14,
         "funfzehn": 15, "sechzehn": 16, "siebzehn": 17, "achtzehn": 18, "neunzehn": 19, "zwanzig": 20}


def fold(text: str) -> str:
    """Lower-case, umlauts folded (ä -> a), punctuation reduced: the form all goal triggers are matched on."""
    t = text.lower().translate(_FOLD)
    t = re.sub(r"[^\w\s'?-]", " ", t)
    return re.sub(r"\s+", " ", t).strip()


def with_digits(t: str) -> str:
    """'um neun uhr' -> 'um 9 uhr', 'zwei nachte' -> '2 nachte' (only number words, not 'ein' before nouns)."""
    def rep(m: re.Match) -> str:
        w = m.group(0)
        return str(_NUMS[w]) if w not in ("ein", "eine") else w
    return re.sub(r"\b(" + "|".join(sorted(_NUMS, key=len, reverse=True)) + r")\b", rep, t)


# ---------------------------------------------------------------------------------------- intents

_W_WORDS = r"(was|wie|wo|wann|warum|wieso|weshalb|welche[rsmn]?|wer|wem|wen|woher|wohin|womit|wofur|wieviel|wie ?viel)"
_VERB_FIRST = (r"(ist|sind|hast|hat|haben|habt|kann|kannst|konnen|konnten|konnte|darf|durfen|mochten|mochtest|"
               r"gibt|gibts|soll|sollte|muss|musst|mussen|wurden|bist|seid|sprichst|kommt|kommst|"
               r"fahrt|geht|gehst|nimmst|nehmen|wollen|willst|machst|macht|kennst|kennen|wissen|weisst|isst|trinkst|"
               r"arbeitest|wohnst|bekomme|brauche ich|kostet)")
QUESTION_RE = re.compile(rf"\?|^({_W_WORDS}|{_VERB_FIRST})\b|\b(oder|nicht wahr|stimmt das)\s*\??$")
REPEAT_RE = re.compile(r"\b(wie bitte|noch ?(ein)?mal|bitte nochmal|langsamer|wiederholen|nicht verstanden|"
                       r"verstehe (das |sie |dich )?nicht|was bedeutet|was heisst|repeat|again|slower|slowly|pardon|"
                       r"sorry\b.*\b(what|understand)|i don'?t understand|what do you mean)\b|^(what|was|hah|hm+)\??$")
STUCK_RE = re.compile(r"\b(ich weiss (es )?nicht|keine ahnung|i don'?t know|help( me)?|hilfe|what (should|can|do) i say|"
                      r"was soll ich sagen|wie sagt man)\b")
GREET_RE = re.compile(r"\b(hallo|hi|hey|guten (morgen|tag|abend)|servus|moin|gruss gott)\b")
THANKS_RE = re.compile(r"\b(danke|vielen dank|dankeschon|thank you|thanks)\b")
BYE_RE = re.compile(r"\b(tschuss|auf wiedersehen|auf wiederhoren|bis bald|bis spater|ciao|bye|goodbye)\b")
HOW_ARE_YOU_RE = re.compile(r"\b(wie geht'?s|wie geht es (dir|ihnen)|und dir|und ihnen|how are you)\b")

_EN = {"the", "a", "an", "is", "are", "i", "you", "what", "how", "do", "does", "can", "want", "would", "like", "please",
       "my", "it", "this", "that", "to", "of", "and", "have", "need", "where", "when", "much", "say", "don't", "dont",
       "know", "understand", "yes", "no", "thanks", "thank", "hello", "sorry", "excuse", "me", "we", "they", "with",
       "for", "in", "on", "at", "be", "was", "will", "could", "should", "your", "speak", "english", "german", "ok",
       "okay", "think", "good", "very", "just", "but", "not", "go", "get", "one", "two", "some"}
_DE = {"ich", "du", "sie", "er", "es", "wir", "ihr", "der", "die", "das", "den", "dem", "ein", "eine", "einen", "ist",
       "bin", "bist", "sind", "habe", "hast", "hat", "haben", "mochte", "mochten", "bitte", "danke", "ja", "nein",
       "nicht", "und", "oder", "aber", "mit", "fur", "auf", "nach", "zu", "von", "wie", "was", "wo", "wann", "gern",
       "gerne", "auch", "noch", "mal", "kann", "konnen", "mein", "meine", "dein", "ihre", "hier", "heute", "morgen",
       "gut", "sehr", "viel", "kein", "keine", "zum", "zur", "im", "am", "um", "gibt", "uns", "mir", "mich", "dir"}


def german_share(text: str) -> float:
    """Share of recognisable function words that are German (1.0 = all German, 0.0 = all English)."""
    words = fold(text).replace("?", " ").split()
    en = sum(w in _EN and w not in _DE for w in words)
    de = sum(w in _DE for w in words)
    if en + de == 0:
        return 1.0
    return de / (en + de)


def is_english(text: str) -> bool:
    words = fold(text).split()
    return len(words) >= 2 and german_share(text) < 0.4


def is_question(text: str) -> bool:
    t = fold(text)
    return bool(QUESTION_RE.search(t))


# ---------------------------------------------------------------------------------------- goals + best hearing

SPOKEN_IGNORED = {"noun_capitalization"}
_UMLAUT_CLASS = {"a": "[aä]", "o": "[oö]", "u": "[uü]"}


def _original_words(text: str, folded_match: str) -> str:
    """The learner's own words for a match found on folded text ('brotchen' -> 'Brötchen', 'berlin' -> 'Berlin')."""
    if folded_match == "?":
        return "?"
    pat = "".join(r"\s+" if c == " " else _UMLAUT_CLASS.get(c, re.escape(c))
                  for c in folded_match.replace("ss", "\0")).replace("\0", "(?:ss|ß)")
    m = re.search(pat, text, re.I)
    words = (m.group(0) if m else folded_match).split()
    # German nouns and place names are capitalised; keep small words ("nach", "um") as they are
    return " ".join(w if w.lower() in ("nach", "bis", "um", "und", "ein", "eine") else w[:1].upper() + w[1:]
                    for w in words)


@lru_cache(maxsize=256)
def _pattern(triggers: str) -> re.Pattern:
    return re.compile(triggers.translate(_FOLD), re.I)


def _goal_hit(g: Goal, variants: list[str], question: bool) -> str | None:
    """Return the matched words if the goal is achieved by this utterance."""
    if g.triggers == QUESTION:
        return "?" if question else None
    pat = _pattern(g.triggers)
    for v in variants:
        m = pat.search(v)
        if m:
            return m.group(0)
    return None


@dataclass
class Understanding:
    text: str                               # the hearing we went with
    newly: list[str] = field(default_factory=list)
    matched: dict[str, str] = field(default_factory=dict)
    errors: list = field(default_factory=list)
    correct: list[str] = field(default_factory=list)
    corrected: str = ""
    question: bool = False
    repeat: bool = False
    stuck: bool = False
    english: bool = False
    greet: bool = False
    thanks: bool = False
    bye: bool = False
    how_are_you: bool = False
    german_share: float = 1.0


def understand(sc: Scenario, goals: dict[str, bool], text: str, alternatives: list[str] | None = None) -> Understanding:
    """Pick the most sensible hearing among the recognition alternatives and read the learner's intent."""
    best: Understanding | None = None
    best_rank: tuple | None = None
    hyps = [text, *[a for a in (alternatives or []) if a and a.strip() and a.strip() != text]][:5]
    for i, h in enumerate(hyps):
        f = fold(h)
        variants = [f, with_digits(f)]
        q = is_question(h) and not REPEAT_RE.search(f)     # "wie bitte?" is not a real question
        newly, matched = [], {}
        for g in sc.goals:
            if goals.get(g.id):
                continue
            hit = _goal_hit(g, variants, q)
            if hit:
                newly.append(g.id)
                matched[g.id] = _original_words(h, hit)
        errors, correct, corrected = extractor.analyse_now(h, sc.language)
        errors = [e for e in errors if e.category not in SPOKEN_IGNORED]   # can't be heard in speech
        rank = (len(newly), -len(errors), -i)       # most goals, fewest slips, then the recogniser's own order
        if best_rank is None or rank > best_rank:
            best_rank = rank
            best = Understanding(text=h, newly=newly, matched=matched, errors=errors, correct=correct,
                                 corrected=corrected, question=q)
    assert best is not None
    f = fold(best.text)
    best.repeat = bool(REPEAT_RE.search(f))
    best.stuck = bool(STUCK_RE.search(f))
    best.english = is_english(best.text)
    best.greet = bool(GREET_RE.search(f))
    best.thanks = bool(THANKS_RE.search(f))
    best.bye = bool(BYE_RE.search(f))
    best.how_are_you = bool(HOW_ARE_YOU_RE.search(f))
    best.german_share = german_share(best.text)
    return best


def signals_for_prompt(u: Understanding, sc: Scenario, goals: dict[str, bool]) -> str:
    """What the understanding layer noticed, for the LLM prompt."""
    open_goals = [g for g in sc.goals if not goals.get(g.id)]
    notes = []
    if u.english:
        hint = open_goals[0].say if open_goals and open_goals[0].say else ""
        notes.append("The learner spoke English: answer in very simple German and give them one short German sentence "
                     f"they could say{f' (for example: {hint})' if hint else ''}.")
    if u.repeat:
        notes.append("They asked you to repeat or did not understand: say your last line again, slower, with simpler words.")
    if u.stuck:
        hint = open_goals[0].say if open_goals and open_goals[0].say else ""
        notes.append(f"They are stuck: offer one sentence they could say{f' ({hint})' if hint else ''}.")
    if u.question and not u.newly:
        notes.append("They asked you a question: answer it in character first.")
    return " ".join(notes) or "Nothing special: react naturally to what they said."


# ---------------------------------------------------------------------------------------- offline dialogue

_ACK = ["Aha, okay.", "Verstehe.", "Ah, gut.", "Okay.", "Alles klar."]
_FREE_TOPICS: list[tuple[str, str, str]] = [
    (r"\b(essen|kochen|koche|pizza|pasta|curry|reis|lieblingsessen|lecker)\b", "Lecker! Ich koche auch gern.",
     "Was kochst du am liebsten?"),
    (r"\b(reise\w*|urlaub|fahren|geflogen|land|stadt|berlin|munchen|indien|deutschland)\b",
     "Oh, das klingt spannend!", "Wohin möchtest du als Nächstes reisen?"),
    (r"\b(arbeit\w*|job|beruf|firma|ausbildung|studium|studiere|uni)\b", "Interessant!",
     "Was gefällt dir an deiner Arbeit oder deinem Studium?"),
    (r"\b(wetter|regen|sonne|kalt|warm|heiss|schnee)\b", "Ja, das Wetter ist wichtig!",
     "Was machst du gern bei schönem Wetter?"),
    (r"\b(hobby|hobbys|sport|fussball|musik|lesen|tanzen|joggen|spielen|filme?|serie\w*)\b", "Cool, das mag ich auch!",
     "Wie oft machst du das?"),
    (r"\b(familie|bruder|schwester|eltern|mutter|vater|kinder|freund\w*)\b", "Schön!",
     "Erzähl mal, was macht ihr gern zusammen?"),
    (r"\b(deutsch|lernen|lerne|sprache|kurs|prufung)\b", "Super, du machst das gut!",
     "Was ist für dich am schwierigsten auf Deutsch?"),
    (r"\b(wochenende|samstag|sonntag|gestern)\b", "Klingt gut!", "Und was hast du nächstes Wochenende vor?"),
]


_OPENERS = {"greet", "polite"}


def next_goal(sc: Scenario, goals: dict[str, bool]) -> Goal | None:
    """The goal to steer toward. Opening courtesies (greeting) are not asked for once the scene has moved on:
    nobody says "say hello first" after you have already ordered."""
    moved_on = any(goals.get(g.id) for g in sc.goals if g.id not in _OPENERS)
    open_goals = [g for g in sc.goals if not goals.get(g.id) and not (moved_on and g.id in _OPENERS)]
    return open_goals[0] if open_goals else None


def _pick(options: list[str], n: int) -> str:
    return options[n % len(options)]


def offline_reply(sc: Scenario, goals: dict[str, bool], u: Understanding, state: dict[str, Any], step: int) -> str:
    """Rule-based partner turn. Mutates `state` (stuck counter, last line, closed flag); the engine saves it."""
    current = next_goal(sc, goals)
    parts: list[str] = []
    last = state.get("last_ai") or sc.opening

    # 1. "Wie bitte?" / "slower" -> repeat the last line, simpler
    if u.repeat and not u.newly:
        state["stuck"] = int(state.get("stuck", 0)) + 1
        line = current.ask if current else last
        extra = f" Sie können zum Beispiel sagen: {current.say}" if current and current.say and state["stuck"] >= 2 else ""
        return f"Natürlich, noch einmal langsam: {line}{extra}"
    # 2. English or "I don't know" -> help with a German sentence to say
    if (u.english or u.stuck) and not u.newly:
        state["stuck"] = int(state.get("stuck", 0)) + 1
        if current and current.say:
            return f"Kein Problem! Auf Deutsch sagen Sie zum Beispiel: {current.say} Versuchen Sie es!"
        return "Kein Problem! Sprich einfach auf Deutsch, ganz langsam. Ich helfe dir."

    # 3. small talk the scene doesn't cover
    if u.how_are_you:
        parts.append("Mir geht es gut, danke!")
    if u.greet and step <= 2 and not any(g.id in ("greet", "polite") for g in sc.goals if g.id in u.newly):
        parts.append("Hallo!")
    # 4. mistakes: recast naturally (never "falsch")
    if u.errors:
        e = u.errors[0]
        # one slip: echo the corrected words; several: the whole corrected sentence (fixes can overlap)
        if len(u.errors) == 1 and len(e.fix.split()) <= 4:
            parts.append(f"Ah, {e.fix}!")
        else:
            parts.append(f"Ah, Sie meinen: {u.corrected[:1].upper() + u.corrected[1:].rstrip('.!?')}.")
    # 5. goals reached: react, using the learner's own words where it fits
    for gid in u.newly:
        g = next(g for g in sc.goals if g.id == gid)
        x = u.matched.get(gid, "")
        react = g.react.replace("{x}", x[:1].upper() + x[1:] if x and x != "?" else "Gern")
        parts.append(react)
    if u.newly:
        state["stuck"] = 0
    elif sc.goals and not u.errors and not u.how_are_you and not (u.greet and step <= 2):
        state["stuck"] = int(state.get("stuck", 0)) + 1
        if u.thanks:
            parts.append("Bitte schön!")
        elif u.question:
            parts.append("Gute Frage, das weiß ich leider nicht genau.")
        else:
            parts.append(_pick(_ACK, step))

    # 6. what next
    if sc.goals and current is None:
        if state.get("closed"):
            parts.append("Wir sind fertig. Sie können das Gespräch jetzt beenden und Ihren Bericht ansehen.")
        else:
            parts.append(sc.closing)
            state["closed"] = True
    elif sc.goals:
        nxt = next_goal(sc, goals)
        if nxt and not (parts and parts[-1].rstrip().endswith("?")):
            parts.append(nxt.ask)
        if nxt and nxt.say and int(state.get("stuck", 0)) >= 2:
            parts.append(f"Sie können zum Beispiel sagen: {nxt.say}")
            state["stuck"] = 0
    else:  # free conversation: react to the topic, then ask a related question
        f = fold(u.text)
        if u.bye:
            parts.append(sc.closing)
        else:
            topic = next(((react, ask) for pat, react, ask in _FREE_TOPICS if re.search(pat, f)), None)
            asked = set(state.get("asked", []))
            if topic and topic[1] not in asked:
                parts.extend(topic)
                state["asked"] = [*asked, topic[1]]
            else:
                if not parts:
                    parts.append(_pick(["Interessant!", "Ah, schön!", "Verstehe.", "Cool!"], step))
                q = next((q for i in range(len(FREE_TALK_QUESTIONS))
                          for q in [FREE_TALK_QUESTIONS[(step + i) % len(FREE_TALK_QUESTIONS)]] if q not in asked),
                         FREE_TALK_QUESTIONS[step % len(FREE_TALK_QUESTIONS)])
                parts.append(q)
                state["asked"] = [*asked, q]
    reply = " ".join(p for p in parts if p)
    state["last_ai"] = reply
    return reply
