"""Deterministic detector for frequent German A1-A2 learner errors.

Why rules as well as an LLM?
* zero cost, zero latency, works offline - the tutor can react to the mistake *in the same reply*
* precise: tuned to avoid false positives (a wrong correction is worse than a missed one)
* small local LLMs are inconsistent at error tagging; rules give a reliable floor

It also detects *correct* use of a pattern, which raises mastery without any drill."""
from __future__ import annotations

import re
from dataclasses import dataclass

SEIN_PARTICIPLES = (
    "gegangen gefahren gekommen geflogen gelaufen geschwommen gereist aufgestanden gestorben geblieben "
    "geworden gewesen passiert umgezogen angekommen eingeschlafen losgefahren zurückgekommen gerannt "
    "eingestiegen ausgestiegen abgefahren mitgekommen gesprungen gefallen"
).split()
HABEN_TO_SEIN = {"habe": "bin", "hab": "bin", "hast": "bist", "hat": "ist", "haben": "sind", "habt": "seid"}

TIME_PLACE_STARTERS = (
    r"heute|morgen|gestern|dann|danach|jetzt|später|bald|oft|manchmal|immer|hier|dort|leider|"
    r"am (?:wochenende|montag|dienstag|mittwoch|donnerstag|freitag|samstag|sonntag|abend|morgen|nachmittag)|"
    r"im (?:sommer|winter|frühling|herbst|januar|februar|märz|april|mai|juni|juli|august|september|oktober|november|dezember)|"
    r"um \d{1,2}(?:[.:]\d{2})? uhr|in deutschland|in indien|nächste woche|letzte woche|jeden tag"
)
PRONOUNS = r"ich|du|er|sie|es|wir|ihr"

DATIVE_PREPS = r"mit|bei|von|zu|aus|nach|seit"
DATIVE_FIX = {"die": "der", "das": "dem", "ein": "einem", "eine": "einer", "meine": "meiner", "mein": "meinem",
              "deine": "deiner", "dein": "deinem", "seine": "seiner", "ihre": "ihrer", "unsere": "unserer"}

MASC_NOUNS = (
    "kaffee tee apfel hund bruder termin job platz kuchen saft salat computer stuhl tisch freund ausweis pass "
    "arzttermin zug bus fahrschein löffel teller schlüssel koffer rock pullover film wein käse fisch"
).split()
ACC_VERBS = (
    "möchte möchten möchtest will willst wollen habe hast hat haben brauche brauchst braucht brauchen kaufe "
    "kaufst kauft kaufen nehme nimmst nimmt nehmen suche suchst sucht suchen sehe siehst sieht sehen esse isst "
    "essen trinke trinkst trinkt trinken bestelle bestellst bestellt bestellen liebe liebst liebt lieben hätte"
).split()

MOTION_VERBS = r"gehe|gehst|geht|gehen|fahre|fährst|fährt|fahren|komme|kommst|kommt|kommen|laufe|läufst|läuft|laufen|fliege|fliegt|fliegen"
STATE_VERBS = r"bin|bist|ist|sind|seid|bleibe|bleibst|bleibt|bleiben|arbeite|arbeitest|arbeitet|arbeiten|wohne|wohnst|wohnt|wohnen|lerne|lernst|lernt|lernen"
FEELINGS = r"kalt|warm|heiß|heiss|langweilig|übel|schwindelig"

COMMON_NOUNS = (
    "kaffee tee wasser brot hund katze schule arbeit haus auto stadt buch freund freundin mutter vater bruder "
    "schwester zeit geld termin arzt bahnhof zug wohnung familie kino supermarkt hause woche wochenende"
).split()
LANGUAGE_NOUN = re.compile(r"\b(lerne|lernst|lernt|lernen|spreche|sprichst|spricht|sprechen)\s+(deutsch|englisch)\b")

GERMAN_MARKERS = set(
    "ich du er sie wir ihr bin bist ist sind habe hast hat haben nicht und der die das ein eine einen mit "
    "auf zu nach gehe gehen heute morgen gestern mir mich sehr gut auch noch schon aber oder wie was wo "
    "lerne lernst lernt spreche sprichst spricht heiße wohne komme fahre möchte trinke esse arbeite kaufe "
    "brauche mag kann muss will danke bitte hallo tschüss am im um ins zum zur vom beim fahren kommen lernen "
    "wohnen arbeiten machen mache macht dann jetzt seine meine deine ihre unsere mein dein uhr jahre weil dass "
    "wenn kein keine".split()
)


@dataclass
class Finding:
    category: str
    kind: str            # error | correct
    original: str        # the learner's sentence
    corrected: str       # sentence after all rule fixes (errors only)
    span: str            # exact wrong text
    fix: str             # replacement text
    explanation: str


def looks_german(text: str) -> bool:
    words = re.findall(r"[a-zäöüß]+", text.lower())
    if len(words) < 2:
        return False
    hits = sum(1 for w in words if w in GERMAN_MARKERS)
    return hits >= 2 or bool(re.search(r"[äöüß]", text.lower())) and hits >= 1


def _split_sentences(text: str) -> list[str]:
    return [s.strip() for s in re.split(r"(?<=[.!?])\s+|\n+", text) if s.strip()]


def _keep_case(src: str, repl: str) -> str:
    return repl[:1].upper() + repl[1:] if src[:1].isupper() else repl


def _rule_perfekt(sentence: str):
    findings, fixed = [], sentence
    pat = re.compile(
        rf"\b(habe|hab|hast|hat|haben|habt)\b([^.!?]{{0,40}}?)\b({'|'.join(SEIN_PARTICIPLES)})\b", re.IGNORECASE
    )
    for m in pat.finditer(sentence):
        if re.search(r"\b(auto|wagen|lkw|motorrad)\b", m.group(2), re.IGNORECASE):
            continue  # "Ich habe das Auto gefahren" is correct
        aux = m.group(1)
        repl = _keep_case(aux, HABEN_TO_SEIN[aux.lower()])
        fixed = fixed.replace(m.group(0), repl + m.group(2) + m.group(3), 1)
        findings.append(("perfekt_sein", m.group(0), repl + m.group(2) + m.group(3),
                         f"'{m.group(3)}' is a movement/change verb, so the Perfekt uses '{repl.lower()}' (sein), not '{aux.lower()}'."))
    correct = re.search(
        rf"\b(bin|bist|ist|sind|seid)\b[^.!?]{{0,40}}?\b({'|'.join(SEIN_PARTICIPLES)})\b", fixed, re.IGNORECASE
    )
    return fixed, findings, bool(correct) and not findings


IRREGULAR_FORMS = {
    "ich": {"bin", "habe", "hab", "kann", "muss", "will", "mag", "möchte", "darf", "soll", "weiß"},
    "du": {"bist", "hast", "kannst", "musst", "willst", "magst", "möchtest", "darfst", "sollst", "weißt"},
    "er": {"ist", "hat", "kann", "muss", "will", "mag", "möchte", "darf", "soll", "weiß"},
    "wir": {"sind"}, "ihr": {"seid"},
}


def _agrees(pron: str, verb: str) -> bool:
    """Only correct word order when the verb form matches the subject; otherwise the sentence has a
    conjugation error too and a plain swap would produce another wrong sentence (left to the LLM detector)."""
    p, v = pron.lower(), verb.lower()
    key = "er" if p in ("er", "es") else p
    if p == "sie":  # she (verb -t) or they (verb -en)
        return v.endswith(("t", "en", "n")) or v in IRREGULAR_FORMS["er"] | {"sind"}
    if v in IRREGULAR_FORMS.get(key, set()):
        return True
    return {"ich": v.endswith("e"), "du": v.endswith("st"), "er": v.endswith("t"),
            "wir": v.endswith(("en", "n")), "ihr": v.endswith("t")}.get(key, False)


def _rule_verb_second(sentence: str):
    pat = re.compile(rf"^(\s*)({TIME_PLACE_STARTERS})\s*,?\s+({PRONOUNS})\s+([a-zäöüß]+)\b", re.IGNORECASE)
    m = pat.match(sentence)
    if m and not _agrees(m.group(3), m.group(4)):
        m = None
    if m:
        adv, pron, verb = m.group(2), m.group(3), m.group(4)
        repl = f"{adv} {verb} {pron.lower() if pron.lower() != 'sie' else pron}"
        wrong = sentence[m.start(2):m.end(4)]
        fixed = sentence[:m.start(2)] + repl + sentence[m.end(4):]
        return fixed, [("verb_second", wrong, repl,
                        f"After '{adv}' at the start, the verb comes 2nd: '{repl}'.")], False
    correct = re.match(rf"^\s*({TIME_PLACE_STARTERS})\s+[a-zäöüß]+\s+({PRONOUNS})\b", sentence, re.IGNORECASE)
    return sentence, [], bool(correct)


def _rule_dative(sentence: str):
    findings, fixed = [], sentence
    pat = re.compile(rf"\b({DATIVE_PREPS})\s+({'|'.join(DATIVE_FIX)})\b(\s+[A-Za-zäöüÄÖÜß]+)?", re.IGNORECASE)
    for m in pat.finditer(sentence):
        prep, art, noun = m.group(1), m.group(2), (m.group(3) or "")
        if prep.lower() == "nach" and noun.strip().lower() == "hause":
            continue
        repl_art = _keep_case(art, DATIVE_FIX[art.lower()])
        wrong = m.group(0)
        repl = f"{prep} {repl_art}{noun}"
        fixed = fixed.replace(wrong, repl, 1)
        extra = " (or 'den' if the noun is plural)" if art.lower() == "die" else ""
        findings.append(("dative_preposition", wrong, repl,
                         f"'{prep.lower()}' always takes the dative: '{art.lower()}' becomes '{repl_art.lower()}'{extra}."))
    correct = re.search(rf"\b({DATIVE_PREPS})\s+(dem|der|einem|einer|meinem|meiner)\b|\b(zum|zur|beim|vom)\b",
                        fixed, re.IGNORECASE)
    return fixed, findings, bool(correct) and not findings


def _rule_accusative(sentence: str):
    findings, fixed = [], sentence
    pat = re.compile(
        rf"\b({'|'.join(ACC_VERBS)})\b((?:\s+\w+){{0,2}}?)\s+(ein|der|kein|mein)\s+({'|'.join(MASC_NOUNS)})\b",
        re.IGNORECASE,
    )
    fix_map = {"ein": "einen", "der": "den", "kein": "keinen", "mein": "meinen"}
    for m in pat.finditer(sentence):
        art = m.group(3)
        repl_art = _keep_case(art, fix_map[art.lower()])
        wrong = f"{art} {m.group(4)}"
        repl = f"{repl_art} {m.group(4)}"
        start = m.start(3)
        fixed = fixed[:start] + fixed[start:].replace(wrong, repl, 1)
        findings.append(("accusative_masculine", wrong, repl,
                         f"'{m.group(4).capitalize()}' is masculine (der) and here it is the object, so '{art.lower()}' becomes '{repl_art.lower()}'."))
    correct = re.search(rf"\b(einen|den|keinen|meinen)\s+({'|'.join(MASC_NOUNS)})\b", fixed, re.IGNORECASE)
    return fixed, findings, bool(correct) and not findings


def _rule_hause(sentence: str):
    findings, fixed = [], sentence
    m = re.search(rf"\b({MOTION_VERBS})\b([^.!?,]{{0,25}}?)\bzu\s+hause\b", sentence, re.IGNORECASE)
    if m:
        wrong = sentence[m.end(2):m.end(0)]
        fixed = fixed.replace(wrong, _keep_case(wrong, "nach Hause"), 1)
        findings.append(("nach_zu_hause", wrong, "nach Hause", "Going home is a direction, so it's 'nach Hause'."))
    m2 = re.search(rf"\b({STATE_VERBS})\b([^.!?,]{{0,25}}?)\bnach\s+hause\b", fixed, re.IGNORECASE)
    if m2 and re.search(rf"\b({'|'.join(SEIN_PARTICIPLES)})\b", fixed[m2.end():], re.IGNORECASE):
        m2 = None  # "Ich bin nach Hause gegangen" is a correct Perfekt, not a location
    if m2:
        wrong = fixed[m2.end(2):m2.end(0)]
        fixed = fixed.replace(wrong, _keep_case(wrong, "zu Hause"), 1)
        findings.append(("nach_zu_hause", wrong, "zu Hause", "Being at home is a location, so it's 'zu Hause'."))
    correct = re.search(rf"\b({MOTION_VERBS})\b[^.!?,]{{0,25}}\bnach hause\b|\b({STATE_VERBS})\b[^.!?,]{{0,25}}\bzu hause\b",
                        fixed, re.IGNORECASE)
    return fixed, findings, bool(correct) and not findings


def _rule_feeling(sentence: str):
    m = re.search(rf"\bich\s+bin\s+(so\s+|sehr\s+)?({FEELINGS})\b", sentence, re.IGNORECASE)
    if m:
        wrong = m.group(0)
        repl = _keep_case(wrong, f"mir ist {m.group(1) or ''}{m.group(2)}".replace("  ", " "))
        fixed = sentence.replace(wrong, repl, 1)
        return fixed, [("dative_feeling", wrong, repl,
                        f"Say '{repl}'. 'Ich bin {m.group(2)}' describes your personality, not how you feel.")], False
    correct = re.search(rf"\bmir\s+ist\s+(so\s+|sehr\s+)?({FEELINGS})\b", sentence, re.IGNORECASE)
    return sentence, [], bool(correct)


def _rule_capitals(sentence: str):
    findings, fixed = [], sentence
    m = LANGUAGE_NOUN.search(sentence)
    if m:
        lang = m.group(2)
        fixed = fixed[:m.start(2)] + lang.capitalize() + fixed[m.end(2):]
        findings.append(("noun_capitalization", lang, lang.capitalize(),
                         f"Languages as nouns are capitalised: '{lang.capitalize()}'."))
    for noun in COMMON_NOUNS:
        for mm in re.finditer(rf"(?<![A-Za-zäöüÄÖÜß])({noun})(?![A-Za-zäöüÄÖÜß])", fixed):
            if mm.start() == 0:
                continue
            if noun == "hause" and re.search(r"(nach|zu)\s+$", fixed[:mm.start()], re.IGNORECASE):
                cap = "Hause"
            else:
                cap = noun.capitalize()
            fixed = fixed[:mm.start()] + cap + fixed[mm.end():]
            findings.append(("noun_capitalization", noun, cap, f"'{cap}' is a noun, so it starts with a capital letter."))
            break
    # one finding is enough for this category per sentence
    return fixed, findings[:1], False



# ---------------------------------------------------------------------------- v0.2 rules
REGULAR_INFINITIVES = (
    "lernen wohnen arbeiten machen spielen kaufen brauchen suchen trinken kochen hören sagen fragen kommen gehen "
    "bleiben finden schreiben bringen denken stehen liegen reisen besuchen bezahlen bestellen zeigen warten öffnen "
    "antworten tanzen schwimmen singen studieren telefonieren verstehen bekommen erklären wiederholen üben"
).split()
IRREGULAR_FINITE = set(
    "habe hast hat haben habt bin bist ist sind seid kann kannst können könnt muss musst müssen müsst will willst "
    "wollen wollt möchte möchtest möchten möchtet darf darfst dürfen soll sollst sollen mag magst mögen fahre fährst "
    "fährt fahren fahrt esse isst essen esst spreche sprichst spricht sprechen sehe siehst sieht sehen nehme nimmst "
    "nimmt nehmen lese liest lesen schlafe schläfst schläft schlafen weiß weißt wissen gebe gibst gibt geben helfe "
    "hilfst hilft helfen werde wirst wird werden".split()
)


def _regular_forms(inf: str) -> set[str]:
    stem = inf[:-2] if inf.endswith("en") else inf[:-1]
    e = "e" if stem.endswith(("t", "d")) or re.search(r"[^aeiouäöülrh]n$", stem) else ""
    du = stem + ("t" if stem.endswith(("s", "ß", "z", "x")) else e + "st")
    return {stem + "e", du, stem + e + "t", inf}


FINITE_FORMS = set(IRREGULAR_FINITE)
for _inf in REGULAR_INFINITIVES:
    FINITE_FORMS |= _regular_forms(_inf)
INFINITIVES = set(REGULAR_INFINITIVES) | {
    "sein", "haben", "essen", "sprechen", "sehen", "nehmen", "lesen", "schlafen", "fahren", "geben", "helfen",
    "werden", "wissen", "aufstehen", "anrufen", "einkaufen", "fernsehen", "mitkommen", "anfangen",
}
SUBORDINATORS = r"weil|dass|wenn|ob|obwohl|damit|bevor|nachdem"
MODALS = (r"kann|kannst|können|könnt|muss|musst|müssen|müsst|will|willst|wollen|wollt|möchte|möchtest|möchten|"
          r"möchtet|darf|darfst|dürfen|soll|sollst|sollen")


def _rule_subordinate(sentence: str):
    """weil/dass/wenn ... the conjugated verb goes to the END of the clause."""
    pat = re.compile(rf"\b({SUBORDINATORS})\s+({PRONOUNS}|man)\s+([a-zäöüß]+)\s+([^,.!?;]+?)(?=\s*(?:[,.!?;]|$))",
                     re.IGNORECASE)
    for m in pat.finditer(sentence):
        sub, pron, verb, rest = m.group(1), m.group(2), m.group(3), m.group(4).strip()
        if verb.lower() not in FINITE_FORMS or not _agrees("er" if pron.lower() == "man" else pron, verb):
            continue
        last = rest.split()[-1] if rest else ""
        if not rest or (last.lower() in FINITE_FORMS and _agrees("er" if pron.lower() == "man" else pron, last)):
            continue  # already verb-final
        repl = f"{sub} {pron} {rest} {verb}"
        fixed = sentence.replace(m.group(0), repl, 1)
        return fixed, [("verb_final_subordinate", m.group(0), repl,
                        f"After '{sub.lower()}' the conjugated verb ('{verb}') goes to the end of the clause.")], False
    correct = re.search(rf"\b({SUBORDINATORS})\s+({PRONOUNS})\s+[^,.!?;]+\s([a-zäöüß]+)\s*(?:[,.!?;]|$)", sentence,
                        re.IGNORECASE)
    ok = bool(correct and correct.group(3).lower() in FINITE_FORMS)
    return sentence, [], ok


SEPARABLE = {
    "aufstehen": ("auf", "stehen"), "anrufen": ("an", "rufen"), "einkaufen": ("ein", "kaufen"),
    "fernsehen": ("fern", "sehen"), "ankommen": ("an", "kommen"), "abfahren": ("ab", "fahren"),
    "mitkommen": ("mit", "kommen"), "aufräumen": ("auf", "räumen"), "einladen": ("ein", "laden"),
    "anfangen": ("an", "fangen"), "aufhören": ("auf", "hören"), "zurückkommen": ("zurück", "kommen"),
    "ausgehen": ("aus", "gehen"), "aufwachen": ("auf", "wachen"),
}
_IRREG_SEP = {"sehen": {"siehst", "sieht"}, "fahren": {"fährst", "fährt"}, "laden": {"lädst", "lädt"},
              "fangen": {"fängst", "fängt"}}
SEP_FORMS: dict[str, tuple[str, str, str]] = {}  # "aufstehe" -> ("auf", "stehe", "aufstehen")
for _full, (_pre, _base) in SEPARABLE.items():
    for _f in _regular_forms(_base) | _IRREG_SEP.get(_base, set()):
        if _f != _base:  # the infinitive form is only wrong with wir/sie: handled below
            SEP_FORMS[_pre + _f] = (_pre, _f, _full)
    SEP_FORMS.setdefault(_pre + _base, (_pre, _base, _full))


def _rule_separable(sentence: str):
    """Ich aufstehe um 7 -> Ich stehe um 7 auf (prefix goes to the end of a main clause)."""
    pat = re.compile(rf"(?<!\w)(?:(\w+)\s+)?({PRONOUNS})\s+({'|'.join(sorted(SEP_FORMS, key=len, reverse=True))})\b"
                     rf"([^,.!?;]*)", re.IGNORECASE)
    for m in pat.finditer(sentence):
        before = (m.group(1) or "").lower()
        if re.fullmatch(SUBORDINATORS, before):
            continue  # "weil ich aufstehe" is correct in a subordinate clause
        pron, word, rest = m.group(2), m.group(3), m.group(4)
        prefix, base_form, full = SEP_FORMS[word.lower()]
        if base_form.endswith("en") and pron.lower() not in ("wir", "sie"):
            continue
        repl = f"{pron} {base_form}{rest.rstrip()} {prefix}".replace("  ", " ")
        wrong = sentence[m.start(2):m.end(4)].rstrip()
        fixed = sentence.replace(wrong, repl, 1)
        return fixed, [("separable_verb", f"{pron} {word}", f"{pron} {base_form} ... {prefix}",
                        f"'{full}' is a separable verb: in a main clause the prefix '{prefix}' goes to the end.")], False
    return sentence, [], False


def _rule_modal(sentence: str):
    """Ich kann sprechen Deutsch -> Ich kann Deutsch sprechen (infinitive at the end)."""
    pat = re.compile(rf"\b({MODALS})\s+([a-zäöüß]+)\s+([^,.!?;]+?)(?=\s*(?:[,.!?;]|$))", re.IGNORECASE)
    for m in pat.finditer(sentence):
        modal, inf, rest = m.group(1), m.group(2), m.group(3).strip()
        if inf.lower() not in INFINITIVES or not rest or re.match(r"(und|oder|aber|sondern)\b", rest, re.IGNORECASE):
            continue
        repl = f"{modal} {rest} {inf}"
        fixed = sentence.replace(m.group(0), repl, 1)
        return fixed, [("modal_infinitive_end", m.group(0), repl,
                        f"With a modal verb ('{modal}') the second verb ('{inf}') goes to the end.")], False
    correct = re.search(rf"\b({MODALS})\s+[^,.!?;]+\s({'|'.join(sorted(INFINITIVES))})\s*(?:[,.!?;]|$)", sentence,
                        re.IGNORECASE)
    return sentence, [], bool(correct)


def _rule_age(sentence: str):
    """Ich habe 20 Jahre -> Ich bin 20 Jahre alt."""
    m = re.search(r"\b(ich|du|er|sie|es|wir|ihr)\s+(habe|hab|hast|hat|haben|habt)\s+(\d{1,3})\s+jahre(\s+alt)?\b",
                  sentence, re.IGNORECASE)
    if m:
        aux = _keep_case(m.group(2), HABEN_TO_SEIN[m.group(2).lower()])
        repl = f"{m.group(1)} {aux} {m.group(3)} Jahre alt"
        fixed = sentence.replace(m.group(0), repl, 1)
        return fixed, [("age_expression", m.group(0), repl,
                        "German uses 'sein' for age: 'Ich bin 20 Jahre alt' (not 'Ich habe 20 Jahre').")], False
    correct = re.search(r"\b(bin|bist|ist|sind|seid)\s+\d{1,3}\s+jahre\s+alt\b", sentence, re.IGNORECASE)
    return sentence, [], bool(correct)


RULES = (_rule_verb_second, _rule_subordinate, _rule_separable, _rule_modal, _rule_age, _rule_perfekt,
         _rule_dative, _rule_accusative, _rule_hause, _rule_feeling, _rule_capitals)


def detect(text: str) -> list[Finding]:
    """Return error and correct-use findings for a learner message."""
    if not looks_german(text):
        return []
    results: list[Finding] = []
    for sentence in _split_sentences(text):
        fixed = sentence
        sentence_findings: list[tuple[str, str, str, str]] = []
        correct_cats: list[str] = []
        for rule in RULES:
            fixed, found, correct = rule(fixed)
            sentence_findings.extend(found)
            if correct:
                correct_cats.append(rule.__name__)
        for cat, wrong, repl, expl in sentence_findings:
            results.append(Finding(cat, "error", sentence, fixed, wrong, repl, expl))
        rule_to_cat = {
            "_rule_perfekt": "perfekt_sein", "_rule_verb_second": "verb_second", "_rule_dative": "dative_preposition",
            "_rule_accusative": "accusative_masculine", "_rule_hause": "nach_zu_hause", "_rule_feeling": "dative_feeling",
            "_rule_subordinate": "verb_final_subordinate", "_rule_modal": "modal_infinitive_end",
            "_rule_age": "age_expression",
        }
        for name in correct_cats:
            cat = rule_to_cat.get(name)
            if cat and not any(f[0] == cat for f in sentence_findings):
                results.append(Finding(cat, "correct", sentence, sentence, "", "", ""))
    return results


def corrected_text(text: str) -> str:
    """Whole message with every rule fix applied (used for the recast in offline mode)."""
    if not looks_german(text):
        return text
    out = []
    for sentence in _split_sentences(text):
        fixed = sentence
        for rule in RULES:
            fixed, _, _ = rule(fixed)
        out.append(fixed)
    return " ".join(out)
