"""Skill / error taxonomy used by Learner Memory.

Each category is a *learnable pattern*, not a single mistake. Errors from chat, speaking and
drills all map onto these ids, which is what lets the tutor say "you keep doing X" across channels.
Teachers can extend this list per course (roadmap: tenant-editable taxonomy)."""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class DrillItem:
    prompt: str
    accept: tuple[str, ...]
    hint: str = ""


@dataclass(frozen=True)
class Category:
    id: str
    label: str
    rule: str
    wrong: str
    right: str
    level: str = "A1"
    bank: tuple[DrillItem, ...] = field(default_factory=tuple)


CATEGORIES: dict[str, Category] = {c.id: c for c in [
    Category(
        "perfekt_sein", "Perfekt with 'sein'",
        "Verbs of movement or change (gehen, fahren, kommen, fliegen, bleiben ...) build the Perfekt with 'sein', not 'haben'.",
        "Ich habe nach Berlin gefahren.", "Ich bin nach Berlin gefahren.", "A2",
        (
            DrillItem("Gestern ___ ich ins Kino gegangen. (habe / bin)", ("bin",), "Movement verb -> sein"),
            DrillItem("Wir ___ mit dem Zug gefahren. (haben / sind)", ("sind",), "fahren = movement"),
            DrillItem("Er ___ zu Hause geblieben. (hat / ist)", ("ist",), "bleiben also takes sein"),
            DrillItem("___ du schon in Deutschland gewesen? (Hast / Bist)", ("bist",), "sein -> gewesen with sein"),
            DrillItem("Ich ___ einen Kaffee getrunken. (habe / bin)", ("habe",), "trinken has an object, no movement"),
        ),
    ),
    Category(
        "verb_second", "Verb in position 2",
        "In a German main clause the conjugated verb is always the 2nd element. If the sentence starts with a time or place, the subject moves after the verb.",
        "Heute ich gehe zur Schule.", "Heute gehe ich zur Schule.", "A1",
        (
            DrillItem("Put in order: morgen / ich / arbeite", ("Morgen arbeite ich.",), "Time first, then the verb"),
            DrillItem("Put in order: am Wochenende / wir / fahren / nach München", ("Am Wochenende fahren wir nach München.",), "Verb stays in position 2"),
            DrillItem("Correct it: 'Dann ich trinke Tee.'", ("Dann trinke ich Tee.",), "Swap subject and verb"),
        ),
    ),
    Category(
        "dative_preposition", "Dative after mit / bei / von / zu / aus / nach / seit",
        "These prepositions always take the dative: der -> dem, die -> der, das -> dem, ein -> einem, eine -> einer.",
        "Ich fahre mit die Bahn.", "Ich fahre mit der Bahn.", "A2",
        (
            DrillItem("Ich fahre mit ___ Bus. (der / dem)", ("dem",), "mit + dative, der Bus -> dem"),
            DrillItem("Sie wohnt bei ___ Freundin. (ihre / ihrer)", ("ihrer",), "feminine dative -> -er"),
            DrillItem("Er kommt aus ___ Türkei. (die / der)", ("der",), "aus + dative, die -> der"),
            DrillItem("Ich gehe zu ___ Arzt. (der / dem)", ("dem",), "zu + dative"),
        ),
    ),
    Category(
        "accusative_masculine", "Accusative: einen / den (masculine)",
        "A masculine direct object changes: ein -> einen, der -> den. (Feminine and neuter don't change.)",
        "Ich möchte ein Kaffee.", "Ich möchte einen Kaffee.", "A1",
        (
            DrillItem("Ich habe ___ Termin beim Arzt. (ein / einen)", ("einen",), "der Termin = masculine"),
            DrillItem("Wir kaufen ___ Tisch. (der / den)", ("den",), "der Tisch -> object -> den"),
            DrillItem("Ich trinke ___ Tee. (ein / einen)", ("einen",), "der Tee"),
            DrillItem("Sie hat ___ Bruder. (ein / einen)", ("einen",), "der Bruder"),
        ),
    ),
    Category(
        "nach_zu_hause", "nach Hause vs. zu Hause",
        "Going home (direction) = nach Hause. Being at home (location) = zu Hause.",
        "Ich gehe zu Hause.", "Ich gehe nach Hause.", "A1",
        (
            DrillItem("Ich bleibe heute ___ Hause. (nach / zu)", ("zu",), "location"),
            DrillItem("Um 18 Uhr fahre ich ___ Hause. (nach / zu)", ("nach",), "direction"),
            DrillItem("Bist du ___ Hause? (nach / zu)", ("zu",), "Where are you? -> location"),
        ),
    ),
    Category(
        "dative_feeling", "Feelings with 'mir ist ...'",
        "Physical feelings use the dative: 'Mir ist kalt'. 'Ich bin kalt' means you are a cold person; 'Ich bin langweilig' means you are boring!",
        "Ich bin kalt.", "Mir ist kalt.", "A2",
        (
            DrillItem("Translate: I am cold.", ("Mir ist kalt.",), "Use mir ist ..."),
            DrillItem("Translate: I am bored.", ("Mir ist langweilig.",), "Careful: not 'Ich bin langweilig'"),
            DrillItem("Translate: I feel sick (nauseous).", ("Mir ist übel.", "Mir ist schlecht."), "mir ist ..."),
        ),
    ),
    Category(
        "noun_capitalization", "Nouns start with a capital letter",
        "Every German noun is capitalised: der Kaffee, die Schule, Deutsch (the language).",
        "Ich lerne deutsch und trinke kaffee.", "Ich lerne Deutsch und trinke Kaffee.", "A1",
        (
            DrillItem("Correct the capitals: 'Ich habe einen hund.'", ("Ich habe einen Hund",), "Which word is a noun?"),
            DrillItem("Write correctly: 'Meine mutter arbeitet in der stadt.'", ("Meine Mutter arbeitet in der Stadt",), "Two nouns"),
        ),
    ),
    Category(
        "verb_final_subordinate", "Verb at the end after weil / dass / wenn",
        "In a subordinate clause (weil, dass, wenn, ob, obwohl ...) the conjugated verb goes to the very END.",
        "..., weil ich habe keine Zeit.", "..., weil ich keine Zeit habe.", "A2",
        (
            DrillItem("Finish correctly: Ich bleibe zu Hause, weil ich (bin / krank) ...", ("weil ich krank bin",), "Verb last"),
            DrillItem("Correct it: 'Ich weiß, dass er hat ein Auto.'", ("Ich weiß, dass er ein Auto hat.",), "dass ... verb at the end"),
            DrillItem("Correct it: 'Wenn ich habe Zeit, lese ich.'", ("Wenn ich Zeit habe, lese ich.",), "wenn ... verb at the end"),
            DrillItem("Combine with 'weil': Ich lerne Deutsch. Ich möchte in Deutschland arbeiten.",
                      ("Ich lerne Deutsch, weil ich in Deutschland arbeiten möchte.",), "Modal goes last after weil"),
        ),
    ),
    Category(
        "separable_verb", "Separable verbs (aufstehen, anrufen ...)",
        "Separable verbs split in a main clause: the prefix goes to the end. 'aufstehen' -> 'Ich stehe um 7 Uhr auf.'",
        "Ich aufstehe um 7 Uhr.", "Ich stehe um 7 Uhr auf.", "A1",
        (
            DrillItem("Write with 'aufstehen': Ich ___ um 6 Uhr ___.", ("stehe ... auf", "stehe auf"), "stehe ... auf"),
            DrillItem("Correct it: 'Er anruft seine Mutter.'", ("Er ruft seine Mutter an.",), "Prefix to the end"),
            DrillItem("Correct it: 'Wir einkaufen am Samstag.'", ("Wir kaufen am Samstag ein.",), "einkaufen = ein + kaufen"),
            DrillItem("Make a sentence: ich / fernsehen / am Abend", ("Ich sehe am Abend fern.", "Am Abend sehe ich fern."), "sehe ... fern"),
        ),
    ),
    Category(
        "modal_infinitive_end", "Modal verb + infinitive at the end",
        "With können, müssen, wollen, möchten, dürfen, sollen the modal is in position 2 and the infinitive goes to the END.",
        "Ich kann sprechen Deutsch.", "Ich kann Deutsch sprechen.", "A1",
        (
            DrillItem("Correct it: 'Ich möchte trinken einen Tee.'", ("Ich möchte einen Tee trinken.",), "Infinitive last"),
            DrillItem("Put in order: ich / muss / heute / arbeiten", ("Ich muss heute arbeiten.", "Heute muss ich arbeiten."), "muss ... arbeiten"),
            DrillItem("Correct it: 'Wir können gehen ins Kino.'", ("Wir können ins Kino gehen.",), "gehen goes last"),
        ),
    ),
    Category(
        "age_expression", "Saying your age",
        "German uses 'sein' for age: 'Ich bin 22 Jahre alt.' ('Ich habe 22 Jahre' is a direct translation and is wrong.)",
        "Ich habe 22 Jahre.", "Ich bin 22 Jahre alt.", "A1",
        (
            DrillItem("Translate: I am 25 years old.", ("Ich bin 25 Jahre alt.", "Ich bin fünfundzwanzig Jahre alt."), "sein + Jahre alt"),
            DrillItem("Meine Schwester ___ 19 Jahre alt. (hat / ist)", ("ist",), "Age uses sein"),
            DrillItem("Ask a friend their age (du).", ("Wie alt bist du?",), "Wie alt ...?"),
        ),
    ),
    # Categories mainly filled by the LLM detector (no deterministic rule yet)
    Category("verb_conjugation", "Verb conjugation", "The verb ending must match the subject (ich gehe, du gehst, er geht ...).",
             "Er gehen nach Hause.", "Er geht nach Hause.", "A1",
             (DrillItem("Du ___ Deutsch. (lernen)", ("lernst",), "du -> -st"),
              DrillItem("Er ___ in Köln. (wohnen)", ("wohnt",), "er -> -t"))),
    Category("article_gender", "Article / gender", "Learn every noun with its article: der Tisch, die Lampe, das Buch.",
             "Das Lampe ist neu.", "Die Lampe ist neu.", "A1",
             (DrillItem("___ Buch ist interessant. (Der / Die / Das)", ("das",), "das Buch"),
              DrillItem("___ Stadt ist schön. (Der / Die / Das)", ("die",), "die Stadt"))),
    Category("preposition_choice", "Choice of preposition", "Some verbs and places need fixed prepositions (warten auf, in die Schule, zum Arzt).",
             "Ich warte für den Bus.", "Ich warte auf den Bus.", "A2",
             (DrillItem("Ich warte ___ den Bus. (für / auf)", ("auf",), "warten auf"),
              DrillItem("Ich interessiere mich ___ Pflege. (für / an)", ("für",), "sich interessieren für"),
              DrillItem("Ich gehe ___ Arzt. (zum / beim)", ("zum",), "Direction to a person: zu"))),
    Category("vocabulary_choice", "Word choice", "The word exists but doesn't fit this meaning or context.",
             "Ich mache ein Foto von mir Familie.", "Ich mache ein Foto von meiner Familie.", "A1",
             (DrillItem("'I spend time' in German: Ich ___ Zeit mit Freunden. (gebe aus / verbringe)", ("verbringe",), "Zeit verbringen"),
              DrillItem("'to take an exam': eine Prüfung ___ (nehmen / machen)", ("machen", "ablegen"), "eine Prüfung machen"))),
    Category("spelling", "Spelling", "Spelling or umlaut mistakes.", "Ich bin mude.", "Ich bin müde.", "A1",
             (DrillItem("Correct the spelling: 'Ich bin mude.'", ("Ich bin müde.",), "u with umlaut"),
              DrillItem("Correct the spelling: 'Ich mochte Tee.' (I would like tea)", ("Ich möchte Tee.",), "möchte has ö"))),
    Category("other", "Other", "Other grammar point.", "", "", "A1"),
]}


def get(category_id: str) -> Category:
    return CATEGORIES.get(category_id, CATEGORIES["other"])


def ids_for_prompt() -> str:
    return "\n".join(f"- {c.id}: {c.label}" for c in CATEGORIES.values())
