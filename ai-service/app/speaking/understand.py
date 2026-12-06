"""Understanding layer for the teacher: what did the learner mean?

Speech recognition delivers things like "okay anna um how do i will see i want to buy a dress in germany please".
This module turns that into a decision:

    classify(text, practising)  ->  Intent(kind, ...)
        kind = "teach"    : a request to learn something; `taught` holds the German to teach
               "repeat"   : again / slower / pardon
               "skip"     : next / something else
               "meaning"  : what does that mean
               "struggle" : too hard / I can't pronounce it
               "ready"    : okay / yes / let me try   (only while a phrase is being practised)
               None       : anything else (small talk, or an attempt at the phrase)

Steps: normalise (contractions, recogniser slips) -> strip fillers -> find the request frame ("how do i say X",
"X in german", "how do i order X") -> resolve X: exact phrasebook match, the grammar layer (lexicon.build),
a professions rule, a single word (lexicon.word), and only then a loose phrasebook match."""
from __future__ import annotations

import re
from dataclasses import dataclass

from . import lexicon

# ------------------------------------------------------------------------------------------- normalise
_FIX = [
    (r"[’`´]", "'"),
    (r"\bi'm\b|\bim\b", "i am"), (r"\bdon'?t\b", "do not"), (r"\bdoesn'?t\b", "does not"), (r"\bdidn'?t\b", "did not"),
    (r"\bcan'?t\b|\bcannot\b", "can not"), (r"\bwon'?t\b", "will not"), (r"\bwhat'?s\b", "what is"),
    (r"\bwhere'?s\b", "where is"), (r"\bhow'?s\b", "how is"), (r"\bthat'?s\b", "that is"), (r"\blet'?s\b", "let us"),
    (r"\bi'?ve\b", "i have"), (r"\byou'?re\b", "you are"), (r"\bi'd\b", "i would"), (r"\bid like\b", "i would like"),
    (r"\bi'll\b", "i will"), (r"\bill (?=take|have|pay|be|go|call|do|see|try|come|get|buy)", "i will "),
    (r"\bit'?s\b", "it is"), (r"\bsomeone'?s\b", "someone"), (r"\bsomebody'?s\b", "someone"), (r"\bwanna\b", "want to"),
    (r"\bgonna\b", "going to"), (r"\bgotta\b", "have to"), (r"\byour welcome\b", "you are welcome"),
    # recogniser slips
    (r"\b(?:will )+will\b", "will"), (r"\bthe germany (?=for|of|word)", "the german "),
    (r"\bwhat is germany for\b", "what is german for"), (r"\bwhat do (we|you|i|people) see\b", r"what do \1 say"),
    (r"\bhow do i will\b", "how do i"), (r"\bhow can i will\b", "how can i"), (r"\bhow i can\b", "how can i"),
    (r"\bhow i (say|tell|ask|order)\b", r"how do i \1"), (r"\bhow we (say|tell)\b", r"how do we \1"),
    (r"\b(how (?:do|can|would|should|to)(?: i| you| we| germans| people| one)?) see\b", r"\1 say"),
    (r"\bto see (?=in german)", "to say "),
    (r"\b(to|i|want to|would like to|need to|can i|where can i|i will) by\b", r"\1 buy"),
    (r"(?<!pay )(?<!go )(?<!travel )(?<!come )\bby (?=(?:a|an|the|some|new|two|three|this|that) )", "buy "),
    (r"\bjerman\b|\bgerman language\b|\bgermany language\b", "german"), (r"\bdeutsch\b", "german"),
    (r"\bgermanys\b", "germans"), (r"\bdr\b", "doctor"), (r"\bdrs\b", "doctors"), (r"\bmr\b", "mister"),
    (r"\bmrs\b", "missus"), (r"\bst\b(?= station| stop)", "street"), (r"\bwi fi\b|\bwi-fi\b", "wifi"), (r"\bgermany (?=person|people|speaker|friend|man|woman)", "german "),
    (r"\bthe german of\b", "the german for"),
]
_FIX = [(re.compile(a), b) for a, b in _FIX]


def normalise(text: str) -> str:
    t = (text or "").lower().replace("ß", "ss")
    t = re.sub(r"[^a-zäöü0-9'’`´ ]+", " ", t)
    t = re.sub(r"\s+", " ", t).strip()
    for rx, repl in _FIX:
        t = rx.sub(repl, t)
    return re.sub(r"\s+", " ", t).strip()


_LEAD = re.compile(
    r"^(?:um+|uh+|er+|hmm+|okay|ok|so|actually|well|and|now|alright|all right|right|yeah|yes|anna|hey anna|hi anna|"
    r"hello anna|teacher|madam|maam|mam|sir|please|can you tell me|could you tell me|please tell me|tell me|"
    r"i want to know|i would like to know|do you know|i have a question|my question is|one more question|"
    r"next question|another question|quick question|then|also|but|just|hey)\s+")
_TAIL = re.compile(
    r"\s+(?:please|anna|okay|ok|teacher|thank you|thanks|i mean|right|for me|now|madam|maam|sir|then|also|too)$")
_IN_GERMAN = re.compile(r"\s+(?:in|into|to) (?:german|the german)$|\s+german$|\s+auf german$")
_IN_GERMANY = re.compile(r"\s+in germany$")
_GERMANY_OK = re.compile(r"\b(work|live|study|move|moving|stay|living|working|studying|travel|arrive|born|job)\b")


def strip_fillers(t: str) -> tuple[str, bool]:
    """Remove polite/filler words around the request. Returns (text, asked_in_german)."""
    in_german = False
    # never strip the thing being asked about: "how do i say please", "i am a teacher"
    frame_end = re.compile(r"(?:^|\s)(?:say|tell|for|is|of|express|mean|word|translate|a|an|the|my|your|to|with|and|am|be)$")
    for _ in range(6):
        before = t
        lead = _LEAD.sub("", t)
        if lead and lead not in ("in german", "in germany"):   # "yes in german" keeps its "yes"
            t = lead
        tail = _TAIL.sub("", t)
        if tail and not frame_end.search(tail):   # "how do i say please" keeps its "please"
            t = tail
        if _IN_GERMAN.search(t):
            t, in_german = _IN_GERMAN.sub("", t), True
        elif _IN_GERMANY.search(t) and not _GERMANY_OK.search(t[:-11]):
            t, in_german = _IN_GERMANY.sub("", t), True          # recogniser wrote "germany" for "german"
        if t == before:
            break
    return t.strip(), in_german


# ------------------------------------------------------------------------------------------- frames
_SAY = re.compile(
    r"^(?:how (?:do|can|could|would|should|shall|will|does|did) (?:i|you|we|one|people|someone|germans) "
    r"(?:say|tell|express|speak|write|pronounce)|how to (?:say|tell|express|pronounce)|"
    r"teach me (?:how to say|to say|the word|the phrase|the sentence|how you say)|teach me|"
    r"can you (?:teach me|help me)(?: how to say| to say| say)?|could you teach me(?: how to say)?|"
    r"what (?:is|are) the german (?:word |phrase |sentence |translation |expression )?(?:for|of)|"
    r"what is german for|the german (?:word |phrase )?for|german (?:word|phrase|translation) for|"
    r"what (?:do|would|should|can|did) (?:i|we|you|people|germans) say (?:for|when|if|to say)|"
    r"what do germans say for|translate|say|the word|the phrase|i want to say|i would like to say|"
    r"i want to learn(?: how to say)?|i would like to learn(?: how to say)?|help me say|how do you call|"
    r"what do you call|meaning of)\s+(?P<c>.+)$")
_ACT = re.compile(
    r"^(?:how (?:do|can|could|would|should|shall|will|does) (?:i|you|we|one|someone|people)|how to|"
    r"what (?:do|should|can|would) (?:i|you|we|people) say (?:to|when i|if i|when you|if you)|what to say (?:to|when)|"
    r"i (?:want|would like|need) to(?: know how to| learn how to| learn to)?|teach me (?:how )?to|"
    r"help me|show me how to|what is the way to|the way to)\s+(?P<c>.+)$")
_WHAT_IS = re.compile(r"^(?:what is|what are|whats|what s|and)\s+(?P<c>.+)$")

# "ask where the toilet is" -> "where is the toilet"
_REWRITE = [
    (r"^(?:ask|tell|say to|wish) (?:someone|somebody|people|a person|the waiter|the waitress|a stranger|them|him|her|"
     r"a friend|my friend|the doctor|the receptionist|the shop assistant|a shop assistant)\s+", ""),
    (r"^ask (?:if|whether) ", ""), (r"^ask (?=where|how|what|when|which|who|for|the|a|an|is|are|do|can)", ""),
    (r"^i (?:need|want|have|would like|must|should) to (?=\w)", ""),     # "i need to order a pizza"
    (r"^say (?:that )?", ""), (r"^tell (?:that )?", ""),
    (r"^where (?:the |a )?(?P<x>.+?) is$", r"where is the \g<x>"),
    (r"^how much (?:the |a |an )?(?P<x>.+?) (?:costs|cost|is)$", r"how much is the \g<x>"),
    (r"^what time it is$", "what time is it"), (r"^if it is (?P<x>.+)$", r"is it \g<x>"),
    (r"^it is (?P<x>far|near|open|expensive)$", r"is it \g<x>"),
    (r"^how (?:they|he|she) (?:are|is)$", "how are you"), (r"^(?:their|his|her) name$", "what is your name"),
    (r"^for (?P<x>.+)$", r"\g<x>"),
]
_REWRITE = [(re.compile(a), b) for a, b in _REWRITE]


def rewrites(c: str) -> list[str]:
    out = [c]
    for _ in range(3):
        for rx, repl in _REWRITE:
            n = rx.sub(repl, out[-1]).strip()
            if n and n != out[-1]:
                out.append(n)
    return list(dict.fromkeys(out))


@dataclass
class Request:
    content: str
    kind: str          # say | act | bare
    explicit: bool     # a clear "teach me" frame was used
    alts: tuple[str, ...] = ()   # other readings of the content, tried in order


def _inner(c: str) -> Request | None:
    """'teach me' + 'how to ask for water': the content is itself an action frame."""
    m = re.match(r"^(?:how to|to|how do i|how can i)\s+(?P<c>.+)$", c)
    if m:
        rest = m.group("c")
        if rest.startswith("say "):
            return Request(rest[4:], "say", True)
        return Request(rest, "act", True)
    return None


# The request can be wrapped around the content in many ways; these unwrap it to "how do i say <content>".
_WRAP = [
    re.compile(r"^in german(?:y)?,? (?P<rest>.+)$"),                                          # in german how do i say X
    re.compile(r"^(?P<c>.+?),? (?:how|what) do (?:you|i|we|germans|people) (?:say|call) (?:that|it|this)$"),  # X how do you say that
    re.compile(r"^(?P<c>.+?),? how (?:is|would) (?:that|it|this) (?:be )?(?:said|say|called)$"),
    re.compile(r"^how (?:is|are|would|do you|does one) (?P<c>.+?) (?:be )?(?:said|say|pronounced|called|translated)$"),  # how is X said
    re.compile(r"^what would (?P<c>.+?) be$"),                                                 # what would X be (in german)
    re.compile(r"^what (?:does|do|is) (?P<c>.+?) mean$"),                                      # what does knife mean in german
    re.compile(r"^(?:the german word|the german for|german for|the word) (?P<c>.+)$"),
]
_FRAME_START = re.compile(r"\b(?:how (?:do|can|could|would|should|to)|teach me|can you teach|what is the german|"
                          r"what do (?:i|we|you) say|tell me how)\b")
_TO_GERMAN = re.compile(r"\s+(?:to|for|with) (?:a |the )?(?:german|germans)(?: person| people| speaker| friend| man| woman| colleague)?$")


def _unwrap(t: str, in_german: bool) -> tuple[str, bool, str | None]:
    """Returns (text, in_german, content-if-a-wrapper-gave-it)."""
    if _TO_GERMAN.search(t):
        t, in_german = _TO_GERMAN.sub("", t), True
    for rx in _WRAP:
        m = rx.match(t)
        if not m:
            continue
        if "rest" in m.groupdict():
            t2, _ = strip_fillers(m.group("rest"))
            return t2, True, None
        if rx.pattern.startswith("^what (?:does") and not in_german:
            continue          # "what does Entschuldigung mean" is a lookup, not a request
        if rx.pattern.startswith("^what would") and not in_german:
            continue
        c, _ = strip_fillers(m.group("c"))
        if c:
            return t, True, c
    return t, in_german, None


def extract(text: str) -> Request | None:
    t, in_german = strip_fillers(normalise(text))
    if not t:
        return None
    t, in_german, wrapped = _unwrap(t, in_german)
    if wrapped:
        return _inner(wrapped) or Request(wrapped, "say", True)
    t, more = strip_fillers(t)
    in_german = in_german or more
    # recognisers turn "um" / "okay anna" into stray words ("a how do i say", "and a how do i"): if a question
    # frame starts within the first three words, whatever comes before it is noise
    if not (_SAY.match(t) or _ACT.match(t)):
        m0 = _FRAME_START.search(t)
        if m0 and len(t[:m0.start()].split()) <= 3:
            t = t[m0.start():]
    m = _SAY.match(t)
    if m:
        c, _ = strip_fillers(m.group("c"))
        return (_inner(c) or Request(c, "say", True)) if c else None
    m = _ACT.match(t)
    if m:
        c, _ = strip_fillers(m.group("c"))
        if c.startswith("say "):
            return Request(c[4:], "say", True)
        return (_inner(c) or Request(c, "act", True)) if c else None
    if in_german:
        # "what is your job in german": the whole question first; "what is apple in german": just "apple"
        m = _WHAT_IS.match(t)
        return Request(t, "say", True, (m.group("c"),) if m else ())
    return Request(t, "bare", False)


# ------------------------------------------------------------------------------------------- resolve
@dataclass
class Taught:
    de: str
    intro: str            # English lead-in, ends right before the German
    en: str               # what it means, for "what does that mean?"
    tip: str | None = None
    phrase_id: str | None = None
    next_id: str | None = None


_PROFESSIONS = {
    "teacher": ("Lehrer", "Lehrerin"), "engineer": ("Ingenieur", "Ingenieurin"), "student": ("Student", "Studentin"),
    "nurse": ("Pflegefachkraft", "Pflegefachkraft"), "doctor": ("Arzt", "Ärztin"), "cook": ("Koch", "Köchin"),
    "chef": ("Koch", "Köchin"), "driver": ("Fahrer", "Fahrerin"), "programmer": ("Programmierer", "Programmiererin"),
    "software developer": ("Softwareentwickler", "Softwareentwicklerin"), "developer": ("Entwickler", "Entwicklerin"),
    "mechanic": ("Mechaniker", "Mechanikerin"), "electrician": ("Elektriker", "Elektrikerin"),
    "accountant": ("Buchhalter", "Buchhalterin"), "waiter": ("Kellner", "Kellnerin"), "waitress": ("Kellnerin", "Kellnerin"),
    "salesperson": ("Verkäufer", "Verkäuferin"), "shop assistant": ("Verkäufer", "Verkäuferin"),
    "pharmacist": ("Apotheker", "Apothekerin"), "lawyer": ("Anwalt", "Anwältin"), "caregiver": ("Pfleger", "Pflegerin"),
    "carer": ("Pfleger", "Pflegerin"), "architect": ("Architekt", "Architektin"), "designer": ("Designer", "Designerin"),
    "manager": ("Manager", "Managerin"), "scientist": ("Wissenschaftler", "Wissenschaftlerin"),
    "farmer": ("Landwirt", "Landwirtin"), "baker": ("Bäcker", "Bäckerin"), "police officer": ("Polizist", "Polizistin"),
    "cleaner": ("Reinigungskraft", "Reinigungskraft"), "it specialist": ("IT-Fachmann", "IT-Fachfrau"),
}
_PROF_RE = re.compile(r"^(?:i am|i work as) (?:a |an )?(?P<p>[a-z ]+?)(?: by profession)?$")


def _profession(c: str) -> Taught | None:
    m = _PROF_RE.match(c)
    if not m or m.group("p") not in _PROFESSIONS:
        return None
    male, female = _PROFESSIONS[m.group("p")]
    de = f"Ich bin {male}"
    alt = f" A woman says Ich bin {female}." if female != male else ""
    return Taught(de, f"For jobs, German uses no article: just Ich bin and the job.{alt} So you say", f"I am a {m.group('p')}")


def resolve(content: str, kind: str = "say", strict: bool = False, alts: tuple[str, ...] = ()) -> Taught | None:
    """German for one request. `strict` (no clear 'teach me' frame): only confident matches."""
    from . import offline_teacher as ot   # phrasebook lives there

    cands = rewrites(content) if kind in ("act", "say") else [content]
    cands += [a for alt in alts for a in rewrites(alt) if a not in cands]
    # 0. one word with a dictionary entry: "rice" -> der Reis (not "price"), unless the phrasebook has that very word
    if len(content.split()) <= 2 and not re.match(r"(?:a|an|one|two|some) ", content):   # "a coffee" is an order
        w = lexicon.word(content)
        if w and not ot.literal_phrase(content):
            return Taught(w.de, w.explain + " Say it with me:", content)
    # 1. a clear frame + a known noun says exactly what was asked: "do you have bread" -> Haben Sie Brot?
    #    (a fixed phrase about bread would answer a different question)
    for c in cands:
        b = lexicon.build(c)
        if b:
            return Taught(b.de, b.explain + " So you say", c)
        t = _profession(c)
        if t:
            return t
    # 2. the phrasebook knows this exact thing (hand-written explanation and tips)
    for c in cands:
        p = ot.exact_phrase(c)
        if p:
            return ot.taught_from(p)
    # 3. one word: "apple" -> der Apfel
    for c in cands:
        w = lexicon.word(c)
        if w:
            return Taught(w.de, w.explain + " Say it with me:", c)
    # 4. a close phrasebook match ("i would like to pay the bill" -> Ich möchte bitte zahlen)
    for c in cands:
        p = ot.find_phrase(c, min_content=0.75 if strict else 0.6)
        if p:
            return ot.taught_from(p)
    return None


# ------------------------------------------------------------------------------------------- intents
REPEAT = re.compile(
    r"^(?:again|repeat|huh|eh|hm+|what was that|what was it|repeat (?:it|that|please|again|once more)|once more|one more time|say it again|"
    r"say (?:that|it) (?:again|once more|one more time|slowly|slower)|(?:can|could) you (?:repeat|say) (?:it|that)(?: again| once more| slowly| slower)?|"
    r"(?:a bit |little )?slower|more slowly|slowly|slowly please|pardon|pardon me|sorry what|what|sorry|come again|"
    r"what did you say|i did not (?:get|catch|hear) (?:it|that|you)|i did not understand(?: you| that| it)?|"
    r"(?:please )?repeat (?:the|that) (?:phrase|word|sentence)|wie bitte|noch einmal|nochmal|"
    r"can you say (?:it|that) more slowly|let me hear it again|play it again|i did not hear)$")
SKIP = re.compile(
    r"^(?:next|skip|pass|skip (?:it|this|that|this one)|next (?:one|phrase|word|sentence|please|question)|"
    r"(?:something|anything) else|teach me something else|(?:give me |teach me |let us do |try )?another (?:one|phrase|word|sentence|thing)|"
    r"let us (?:do|try|learn|move on to) (?:another|something|a different|the next)(?: one| phrase| thing)?(?: else)?|"
    r"(?:a )?different (?:one|phrase|word)|move on|let us move on|i want to (?:learn|try|do) something else|"
    r"(?:i want |give me )?(?:a )?new (?:phrase|word|one)|i do not want this one|change (?:the )?(?:phrase|topic)|"
    r"something different|i want another one|go to the next one|next topic)$")
MEANING = re.compile(
    r"^(?:what does (?:that|it|this|the phrase|the word) mean|what is the meaning(?: of (?:that|it|this))?|meaning|"
    r"what did (?:that|it) mean|what is that in english|what is it in english|in english|translate (?:that|it)|"
    r"what does that mean in english|what does it mean in english|what is the english|tell me the meaning)$")
STRUGGLE = re.compile(
    r"\b(?:i do not know how(?: to say it| to say that| to pronounce it)?|(?:it is|that is|this is|its|it s)?\s*(?:too |very |so )?"
    r"(?:difficult|hard)(?: to say| to pronounce)?|too fast|i can not (?:say|pronounce|do) (?:it|that|this)|"
    r"how do i pronounce (?:it|that|this)|help me (?:pronounce|say) (?:it|that|this)|i am struggling|break it down|"
    r"(?:say it )?(?:word by word|syllable by syllable)|i can not do it|i give up|i do not get the pronunciation)\b")
READY = re.compile(
    r"^(?:ok|okay|yes|yeah|yep|yup|sure|alright|all right|fine|ready|i am ready|let me try|let us try|let me try it|"
    r"let us go|go|go ahead|got it|i got it|i understand|understood|right|cool|great|good|nice|perfect)"
    r"(?: (?:let me try|let me try it|i will try|i am ready|ready|let us go|go|sure|okay|ok|thanks|thank you|teacher|anna|now))*$")


@dataclass
class Intent:
    kind: str | None
    taught: Taught | None = None
    request: Request | None = None


def classify(text: str, practising: str | None = None) -> Intent:
    t = normalise(text)
    core, _ = strip_fillers(t)
    core = core or t
    _, asked_in_german = strip_fillers(t)
    if not practising and not asked_in_german:     # "can you repeat that in german" is a request, not a repeat
        if REPEAT.match(core):
            return Intent("repeat")
        if MEANING.match(core):
            return Intent("meaning")
    if practising:
        for kind, rx in (("repeat", REPEAT), ("skip", SKIP), ("meaning", MEANING)):
            if rx.match(core) or rx.match(t):
                return Intent(kind)
        if STRUGGLE.search(t) and not _SAY.match(core):
            return Intent("struggle")
        if READY.match(t) or READY.match(core):
            return Intent("ready")
        if SOCIAL.search(t):
            return Intent("social")
    req = extract(text)
    if req and req.explicit:
        taught = resolve(req.content, req.kind, alts=req.alts) or _gerund(req.content, req.kind)
        return Intent("teach", taught, req)
    if practising:
        kind = garbled_control(t)
        if kind:
            return Intent(kind)
    # the recogniser garbled the first words ("place the german word for umbrella"): drop up to 3 and retry
    words = t.split()
    for i in range(1, min(4, len(words) - 1)):
        r = extract(" ".join(words[i:]))
        if r and r.explicit:
            taught = resolve(r.content, r.kind, alts=r.alts) or _gerund(r.content, r.kind)
            if taught:
                return Intent("teach", taught, r)
    return Intent(None, None, req)


_GERUND = {"ordering": "order", "buying": "buy", "asking": "ask", "getting": "get", "finding": "find",
           "booking": "book", "paying": "pay", "saying": "say", "greeting": "greet", "introducing": "introduce"}


def _gerund(content: str, kind: str) -> Taught | None:
    """"(county line) ordering coffee" -> "order coffee": a garbled start, then a gerund topic."""
    ws = content.split()
    for i, w in enumerate(ws):
        if w in _GERUND and i + 1 < len(ws):
            rest = " ".join([_GERUND[w]] + ws[i + 1:])
            return resolve(rest, "act") or resolve("i want to " + rest, kind)
    return None


# key words that survive a mangled recognition of a short control phrase ("the next cleese", "slower police")
_GARBLED = [("skip", re.compile(r"\b(?:next|another|skip|different)\b")),
            ("meaning", re.compile(r"\b(?:mean|meaning|means|english)\b")),
            ("struggle", re.compile(r"\b(?:difficult|hard|too fast)\b")),
            ("repeat", re.compile(r"\b(?:again|slower|slowly|repeat|pardon)\b")),
            ("ready", re.compile(r"\b(?:me try|let me|ready)\b"))]


def garbled_control(t: str) -> str | None:
    if len(t.split()) > 5 or _SAY.match(t):
        return None
    for kind, rx in _GARBLED:
        if rx.search(t):
            return kind
    return None


CONTROL = {"repeat", "skip", "meaning", "struggle", "ready"}


def understood(text: str) -> bool:
    """Does this hearing make sense as a request? (used to pick among speech-recognition alternatives)"""
    it = classify(text)
    if it.kind == "teach":
        return it.taught is not None
    if it.kind:
        return True
    return bool(it.request and resolve(it.request.content, "say", strict=True))

# greetings, thanks, "who are you", goodbye in the middle of practice: answer the person, don't grade it
SOCIAL = re.compile(
    r"^(?:hi|hello|hey|hallo|good (?:morning|afternoon|evening))(?: anna| there| teacher)?$|^(?:ok |okay )?(?:thank you|thanks)\b|"
    r"\bwho are you\b|\bwhat is your name\b|^(?:bye|goodbye|see you)\b|\bi have to go\b|^(?:hi |hello )?(?:anna )?how are you\b|"
    r"\bwhat can you do\b|\bhow does this work\b")
CONTROL = CONTROL | {"social"}
