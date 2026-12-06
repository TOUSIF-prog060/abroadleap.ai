"""Offline teacher: the conversational German teacher used when no AI model is connected.

It cannot generate new language like ChatGPT, so it works from a hand-written phrasebook (phrasebook.json,
~115 everyday phrases, each with an English explanation of when to use it) and behaves like a teacher:
  * teaches: English explanation first, then the German, then "now you try"   (same flow as the AI prompt)
  * converses: hello / how are you / thanks / bye / "I'm tired" / "who are you" / "what can you do"
  * helps: "again" / "slower" repeats the last phrase; "what does Entschuldigung mean?" looks it up
  * leads: after a phrase is said correctly it offers the natural next one ("Shall I teach you ...? Say yes.")
  * copes with speech recognition: fuzzy word matching, so "how do i will see i want to buy a dress" still works

With an OpenAI key the AI prompt in teacher.py takes over and this module is only the safety net."""
from __future__ import annotations

import difflib
import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from . import pronounce
from .teacher import Attempt


@dataclass(frozen=True)
class Phrase:
    id: str
    en: tuple[str, ...]      # English ways a learner asks for it; en[0] doubles as its label
    de: str
    intro: str               # English lead-in: when / how you use it
    next: str | None         # the natural follow-up phrase
    weak: bool               # generic single word: loses ties against specific phrases
    tip: str | None


_CONTRACTIONS = [(r"\bi'm\b", "i am"), (r"\bwhat's\b", "what is"), (r"\bit's\b", "it is"), (r"\bdon't\b", "do not"),
                 (r"\bdidn't\b", "did not"), (r"\byou're\b", "you are"), (r"\byour welcome\b", "you are welcome"),
                 (r"\bi'll\b", "i will"), (r"\bi'd\b", "i would"), (r"\bcan't\b", "cannot"), (r"\bthat's\b", "that is"),
                 (r"\bsomeone's\b", "someone")]
STOP = {"a", "an", "the", "to", "please", "in", "german", "deutsch", "say", "said", "saying", "word", "for"}


def _norm(text: str) -> str:
    t = text.lower().replace("’", "'").replace("ß", "ss")
    for pattern, repl in _CONTRACTIONS:
        t = re.sub(pattern, repl, t)
    return re.sub(r"[^a-zäöü' ]+", " ", t).strip()


def _tokens(text: str) -> list[str]:
    return [w for w in _norm(text).split() if w not in STOP]


def _load() -> list[Phrase]:
    data = json.loads(Path(__file__).with_name("phrasebook.json").read_text(encoding="utf-8"))
    return [Phrase(d["id"], tuple(d["en"]), d["de"], d["intro"], d.get("next"), d.get("weak", False), d.get("tip"))
            for d in data]


PHRASES = _load()
BY_ID = {p.id: p for p in PHRASES}
BY_DE = {_norm(p.de): p for p in PHRASES}
_KEYS = [(p, _tokens(k)) for p in PHRASES for k in p.en]
# Specific words ("coffee", "dress") count more than common ones ("i", "would", "is"): weight = 1 / phrases using it
_DF: dict[str, int] = {}
for _p in PHRASES:
    for _w in {w for k in _p.en for w in _tokens(k)}:
        _DF[_w] = _DF.get(_w, 0) + 1


def _same(a: str, b: str) -> bool:
    if a == b:
        return True
    if len(a) >= 4 and len(b) >= 4:
        if a.rstrip("s") == b.rstrip("s"):
            return True
        # spelling noise, not a different word: same first letter ("rice" is not "price")
        return a[0] == b[0] and difflib.SequenceMatcher(None, a, b).ratio() >= 0.85
    return False


def find_phrase(text: str, min_content: float = 0.0) -> Phrase | None:
    """Best phrase for what the learner asked. Every word of a short key must appear (fuzzily) in the question;
    longer keys need 3 of 4. Then the most specific match wins: rare words weigh more than common ones, so
    "I would like a coffee" -> coffee, and "thank you very much" beats "thank you".
    `min_content`: share of the question's own words the key must explain (so "how much is the rent" does not
    become "how much is it")."""
    q = _tokens(text)
    best, best_rank = None, None
    for phrase, key in _KEYS:
        if not key:
            continue
        hits = [k for k in key if any(_same(k, w) for w in q)]
        cov = len(hits) / len(key)
        if cov < (1.0 if len(key) <= 2 else 0.75):
            continue
        if min_content and q and sum(1 for w in q if any(_same(w, k) for k in key)) / len(q) < min_content:
            continue
        weight = sum(1 / _DF.get(k, 1) for k in hits)
        rank = (round(weight, 3), cov, not phrase.weak, len(key))
        if best_rank is None or rank > best_rank:
            best, best_rank = phrase, rank
    return best


_SOFT = {"i", "you", "it", "is", "am", "are", "do", "can", "my", "your", "me", "some", "one", "will", "would", "of",
         "want", "like", "please", "so", "really", "have", "got"}


def exact_phrase(text: str) -> Phrase | None:
    """A phrasebook entry that says exactly this: every word on both sides matches (small words aside)."""
    q = _tokens(text)
    if not q:
        return None
    best, best_len = None, 0
    for phrase, key in _KEYS:
        if not key:
            continue
        if all(any(_same(k, w) for w in q) for k in key) and all(any(_same(w, k) for k in key) or w in _SOFT for w in q):
            if best is None or (best.weak and not phrase.weak) or len(key) > best_len:
                best, best_len = phrase, len(key)
    return best


def literal_phrase(text: str) -> Phrase | None:
    """A phrasebook key that is literally this text ("coffee" -> Einen Kaffee, bitte)."""
    t = _norm(text)
    for phrase in PHRASES:
        if any(_norm(k) == t for k in phrase.en):
            return phrase
    return None


def taught_from(p: Phrase):
    from .understand import Taught
    return Taught(p.de, p.intro, p.en[0], _phrase_tip(p), p.id, p.next)


def find_german(text: str) -> Phrase | None:
    """Reverse lookup for "what does X mean?"."""
    x = _norm(text)
    best, score = None, 0.0
    for de_norm, phrase in BY_DE.items():
        s = 1.0 if set(x.split()) <= set(de_norm.split()) else difflib.SequenceMatcher(None, x, de_norm).ratio()
        if s > score:
            best, score = phrase, s
    return best if score >= 0.7 else None


# ---------------------------------------------------------------------------------------- pronunciation tips

SOUND_TIPS: list[tuple[str, str]] = [
    ("sch", "sch is just like the English sh"),
    ("ch", "the ch is a soft hiss, like a cat, not a k"),
    ("ü", "for ü, say ee with rounded lips"),
    ("ö", "for ö, say ay with rounded lips"),
    ("ä", "ä sounds like the e in bed"),
    ("ei", "ei sounds like the English word eye"),
    ("ie", "ie sounds like ee"),
    ("eu", "eu sounds like oy in boy"),
    ("z", "z sounds like ts"),
    ("w", "w sounds like an English v"),
    ("v", "v usually sounds like an English f"),
]


def sound_tip(word: str) -> str:
    w = word.lower()
    for pattern, tip in SOUND_TIPS:
        if pattern in w:
            return tip + "."
    if w.endswith("e"):
        return "say the final e as a short uh."
    if "r" in w:
        return "the r comes from the back of the throat."
    return "say it slowly, one syllable at a time."


def _phrase_tip(p: Phrase) -> str:
    if p.tip:
        return p.tip
    for word in re.findall(r"[A-Za-zÄÖÜäöüß]+", p.de):
        for pattern, tip in SOUND_TIPS:
            if pattern in word.lower():
                return f'In "{word}", {tip}.'
    return ""


# ---------------------------------------------------------------------------------------- conversation

TEACH_RE = re.compile(r"\b(how (do|can|would|could|should|to|does one)|in german|teach me|translate|"
                      r"what (do|would) (i|you|we) say|tell me how|what is the german)\b")
YES_RE = re.compile(r"^(yes|yeah|yep|yup|sure|ok|okay|please|go on|go ahead|let us go|why not|teach me|of course)\b")
NO_RE = re.compile(r"^(no|nope|not now|later|no thanks|no thank you)\b")
REPEAT_RE = re.compile(r"\b(again|repeat|slower|slowly|once more|one more time|did not (get|catch|hear)|pardon|"
                       r"sorry what|come again)\b|^what$")
MEANING_RE = re.compile(r"what (does|do|is) (?P<a>.+?) mean\b|meaning of (?P<b>.+)|what is (?P<c>.+?) in english")
HOW_ARE_YOU_RE = re.compile(r"^((hi|hello|hey) )?(anna )?how are you( doing| today)?( anna)?$")
GREETING_RE = re.compile(r"^(hi|hello|hey|hallo|good (morning|afternoon|evening))( anna| there| teacher)?$")
THANKS_RE = re.compile(r"^(ok |okay )?(thank you|thanks)( so much| a lot| very much)?( anna| teacher)?$")
BYE_RE = re.compile(r"\b(bye|goodbye|see you|that is all|i have to go|end the lesson|stop the lesson)\b")
FEELING_RE = re.compile(r"\b(tired|hard|difficult|confus\w*|frustrat\w*|cannot do|stressed|too fast|give up)\b")
WHO_RE = re.compile(r"\b(who are you|what is your name|are you (a )?(human|robot|real|ai|bot))\b")
HELP_RE = re.compile(r"\b(what can you do|how does this work|what should i (say|do|ask)|what can i ask)\b")
FINE_RE = re.compile(r"^(i am|i feel) (fine|good|great|okay|ok|well|very well)\b")

GOOD = ["Good!", "Nice!", "Well done!", "That works!"]
PRAISE = ["Perfect!", "Very good!", "Excellent, that sounded natural!", "Great job!", "Spot on!", "Lovely!"]
YOUR_TURN = ["Now you try:", "Your turn, say it after me:", "Now you say it:"]
TOPICS = ["ordering food in a café", "shopping for clothes", "buying a train ticket", "asking for directions",
          "talking to a doctor", "introducing yourself", "a job interview"]


def _pick(options: list[str], state: dict[str, Any]) -> str:
    return options[int(state.get("n", 0)) % len(options)]


def _end(de: str) -> str:
    return "" if de[-1] in "?!." else "."


def teach(p, state: dict[str, Any], lead: str = "") -> str:
    """Teach a phrasebook Phrase or a built understand.Taught: English first, the German, a tip, your turn."""
    if isinstance(p, Phrase):
        p = taught_from(p)
    state["last"], state["offer"] = p.de, None
    state["last_en"], state["last_next"] = p.en, p.next_id
    tip = p.tip if p.tip is not None else _de_tip(p.de)
    return (f"{lead}{p.intro} <de>{p.de}</de>{_end(p.de)} {tip + ' ' if tip else ''}"
            f"{_pick(YOUR_TURN, state)} <practice>{p.de}</practice>")


def _de_tip(de: str) -> str:
    for word in re.findall(r"[A-Za-zÄÖÜäöüß]+", de):
        for pattern, tip in SOUND_TIPS:
            if pattern in word.lower():
                return f'In "{word}", {tip}.'
    return ""


def _slow(de: str, state: dict[str, Any]) -> str:
    """Too hard: break it down word by word, then the whole phrase."""
    words = re.findall(r"[A-Za-zÄÖÜäöüß']+", de)
    state["last"] = de
    if len(words) <= 1:
        return (f"No problem, we'll go slowly. Listen to each sound: <de>{de}</de>. {_sentence(sound_tip(de))} "
                f"Now you, nice and slow: <practice>{de}</practice>")
    parts = ". ".join(f"<de>{w}</de>" for w in words)
    return (f"No problem, we'll go slowly, word by word. {parts}. Now the whole phrase, slowly: <practice>{de}</practice>")


def _offer_next(p: Phrase | None, state: dict[str, Any]) -> str:
    nxt = BY_ID.get(p.next) if p and p.next else None
    if not nxt:
        return "What would you like to learn next?"
    state["offer"] = nxt.id
    return f'A useful next one is how to say "{nxt.en[0]}". Shall I teach you? Just say yes.'


def _attempt_reply(a: Attempt, state: dict[str, Any]) -> str:
    """Correction layer: say what was heard, which sound to fix and how, model the word alone, then the phrase."""
    p = BY_DE.get(_norm(a.target))
    fix = a.corrections[0] if a.corrections else None
    word = _display(a.target, fix["word"] if fix else (a.missed[0] if a.missed else a.target))
    tip = _sentence(fix["tip"] if fix else sound_tip(word))
    if a.passed:
        said = a.target.rstrip("?!.")
        if fix:   # right, but one sound can be better: a teacher still polishes it
            return (f"{_pick(GOOD, state)} I understood <de>{said}</de>. One small thing: {tip[:1].lower() + tip[1:]} "
                    f"Listen: <de>{word}</de>. {_offer_next(p, state)}")
        return f"{_pick(PRAISE, state)} You said <de>{said}</de> clearly. {_offer_next(p, state)}"
    if a.gave_up:
        state["offer"] = None
        return (f"That one is tricky, and that's completely normal. Listen once more: <de>{a.target}</de>{_end(a.target)} "
                "We'll come back to it later. What would you like to learn now?")
    heard = fix["heard"] if fix else ""
    said = (f'I heard "{heard}", but it should be <de>{word}</de>.' if heard and _norm(heard) != _norm(word)
            else f"I didn't quite catch <de>{word}</de>.")
    if a.number == 1:
        return (f"Almost! {said} {tip} Listen: <de>{word}</de>. "
                f"{'Now the whole phrase' if len(a.target.split()) > 1 else 'Now you'}: <practice>{a.target}</practice>")
    return (f"Closer! Let's take it slowly. Just this word first: <de>{word}</de>. {tip} "
            f"{'Now all together' if len(a.target.split()) > 1 else 'Now you'}: <practice>{a.target}</practice>")


def _display(target: str, word: str) -> str:
    """The word as written in the target phrase (with its capital letters and umlauts)."""
    for w in re.findall(r"[A-Za-zÄÖÜäöüß]+", target):
        if w.lower() == word.lower():
            return w
    return word


def _sentence(tip: str) -> str:
    tip = tip.strip().rstrip(".")
    return tip[:1].upper() + tip[1:] + "."


def reply(text: str, attempt: Attempt | None, state: dict[str, Any]) -> str:
    """One offline teacher turn. Mutates `state` (last phrase, pending offer, turn counter); the engine saves it."""
    from . import understand

    state["n"] = int(state.get("n", 0)) + 1
    if attempt and not attempt.off_topic:
        return _attempt_reply(attempt, state)

    practising = attempt.target if attempt else None
    intent = understand.classify(text, practising)
    last = practising or state.get("last")
    t = _norm(text)
    words = t.split()
    offer = BY_ID.get(state.get("offer") or "")
    if intent.kind is None and last and not offer:     # a mangled "next one" / "say it slower" right after a phrase
        k = understand.garbled_control(understand.normalise(text))
        if k:
            intent = understand.Intent(k)
    if intent.kind in ("repeat", "meaning", "struggle") and not last:
        return ("We haven't started a phrase yet. Ask me how to say something in German, "
                "for example: how do I order a coffee?")

    # ---- while a phrase is being practised (or right after): the learner steers the lesson
    if intent.kind == "repeat" and last:
        return f"Of course. Listen carefully, nice and slow: <practice>{last}</practice>"
    if intent.kind == "ready" and practising:
        return f"{_pick(['Great!', 'Okay!', 'Good.'], state)} Listen once more, then say it: <practice>{practising}</practice>"
    if intent.kind == "struggle" and last:
        return _slow(last, state)
    if intent.kind == "meaning" and last:
        en = state.get("last_en") or (BY_DE[_norm(last)].en[0] if _norm(last) in BY_DE else None)
        meaning = f'<de>{last}</de> means "{en}".' if en else f"<de>{last}</de> is the German for what you asked me."
        return f"{meaning} Now you try: <practice>{last}</practice>"
    if intent.kind == "skip":
        nxt = BY_ID.get(state.get("last_next") or "")
        if nxt and _norm(nxt.de) != _norm(last or ""):
            return teach(nxt, state, lead="Sure, let's try a new one. ")
        state["offer"], state["last"] = None, None
        return ("Sure, let's leave that one. What would you like to learn next? "
                "For example, how to ask for the bill or how to introduce yourself.")

    # ---- answers to "Shall I teach you ...?"
    if offer and intent.kind != "teach" and len(words) <= 5:
        if YES_RE.search(t):
            return teach(offer, state)
        if NO_RE.search(t):
            state["offer"] = None
            return "No problem. What would you like to learn instead?"
    # the learner says the last phrase again on their own: that's practice, praise it
    if intent.kind != "teach" and state.get("last") and len(words) <= 8:
        chk = pronounce.check(state["last"], text, None)
        if chk["word_accuracy"] >= 85:
            nxt = BY_ID.get(state.get("offer") or "")
            more = (f'Shall I teach you how to say "{nxt.en[0]}"? Just say yes.' if nxt
                    else "What would you like to learn next?")
            return f"Yes, exactly: <de>{state['last']}</de>{_end(state['last'])} You've got it. {more}"

    # ---- "how do I say ...?"
    if intent.kind == "teach":
        if intent.taught:
            return teach(intent.taught, state)
        topics = ", ".join(TOPICS[(state['n'] + i) % len(TOPICS)] for i in range(3))
        return ("Sorry, I can't build that one in offline mode yet. Once my AI connection is set up, I can teach you "
                f"anything. Try a shorter sentence, or ask me about {topics}.")

    # "what does Entschuldigung mean?"
    m = MEANING_RE.search(t)
    if m:
        p = find_german(m.group("a") or m.group("b") or m.group("c"))
        if p:
            state["last"], state["offer"], state["last_en"], state["last_next"] = p.de, None, p.en[0], p.next
            return f'<de>{p.de}</de> means "{p.en[0]}". {p.intro} <de>{p.de}</de>{_end(p.de)} Say it with me: <practice>{p.de}</practice>'
        if not find_phrase(t):
            return ("I don't know that word in offline mode yet. Ask me how to say something instead, "
                    "for example how to ask for the bill.")

    # ---- small talk: a real teacher answers the person first
    if HOW_ARE_YOU_RE.search(t):
        state["last"], state["last_en"], state["last_next"] = "Mir geht es gut, danke", "I'm fine, thanks", "and_you"
        return ("I'm doing great, thanks for asking! In German you'd answer <de>Mir geht es gut, danke</de>. "
                "Let's practise it: <practice>Mir geht es gut, danke</practice>")
    if GREETING_RE.search(t):
        return ("Hello! Lovely to hear you. What would you like to learn today? "
                "For example, how to order a coffee or how to introduce yourself.")
    if THANKS_RE.search(t):
        return f"You're very welcome! In German you'd answer <de>Bitte schön</de>. {_offer_next(BY_ID.get('thank_you'), state) if not state.get('offer') else 'What shall we learn next?'}"
    if WHO_RE.search(t):
        return ("I'm Anna, your AI German teacher. Ask me how to say anything, I'll say it in German, "
                "you repeat it, and I'll help you with the pronunciation.")
    if HELP_RE.search(t):
        topics = ", ".join(TOPICS[(state['n'] + i) % len(TOPICS)] for i in range(3))
        return (f"Ask me how to say something in German, like how do I order a coffee. I can help with {topics}, "
                "and much more. Then you repeat it and I check your pronunciation.")
    if FEELING_RE.search(t) or understand.STRUGGLE.search(understand.normalise(text)):
        return ("I understand, German can feel hard at first, and you're doing better than you think. "
                "Let's go slowly, one short phrase at a time. What would you like to try?")
    if FINE_RE.search(t) and not find_phrase(t.replace("fine", "").replace("good", "")):
        return "Glad to hear it! What would you like to learn today?"
    if BYE_RE.search(t):
        return "It was lovely practising with you. <de>Tschüss</de>, and see you next time!"

    # ---- a plain English sentence: they most likely want it in German
    if intent.request:
        taught = understand.resolve(intent.request.content, "say", strict=True)
        if taught:
            return teach(taught, state)
    return ("Sorry, I didn't quite get that. You can ask me how to say something in German, "
            "for example: how do I ask for the bill?")
