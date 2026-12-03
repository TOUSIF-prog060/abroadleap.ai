"""Practice test question bank (reference data, German A1-A2).

Every question is tagged with a Learner Memory category, so a test result updates the same Error DNA
as chat, speaking and drills. Teachers will be able to add questions per course (roadmap); the
structure maps 1:1 to a `questions` table in production.

kind: mcq (choose one option) | gap (fill the gap) | transform (rewrite the sentence)"""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class Question:
    id: str
    lesson: str
    level: str
    category: str
    kind: str
    prompt: str
    accept: tuple[str, ...]
    options: tuple[str, ...] = field(default_factory=tuple)
    explanation: str = ""

    def public(self) -> dict:
        return {"id": self.id, "lesson": self.lesson, "level": self.level, "category": self.category,
                "kind": self.kind, "prompt": self.prompt, "options": list(self.options)}


Q = Question
QUESTIONS: tuple[Question, ...] = (
    # --- Lektion 2: Präsens / conjugation
    Q("q_conj_1", "L2", "A1", "verb_conjugation", "mcq", "Du ___ sehr gut Deutsch.", ("sprichst",),
      ("sprecht", "sprichst", "spreche", "spricht"), "sprechen is irregular: du sprichst, er spricht."),
    Q("q_conj_2", "L2", "A1", "verb_conjugation", "gap", "Er ___ in Hamburg. (wohnen)", ("wohnt",),
      explanation="er/sie/es + -t: er wohnt."),
    Q("q_conj_3", "L2", "A1", "verb_conjugation", "mcq", "___ du heute Abend Zeit?", ("Hast",),
      ("Habt", "Hast", "Hat", "Habe"), "haben: du hast."),
    Q("q_conj_4", "L2", "A1", "verb_conjugation", "gap", "Wir ___ jeden Tag mit dem Bus. (fahren)", ("fahren",),
      explanation="wir + infinitive form: wir fahren."),
    Q("q_conj_5", "L2", "A1", "verb_conjugation", "mcq", "Sie (she) ___ gern Pizza.", ("isst",),
      ("esst", "isst", "esse", "essen"), "essen is irregular: du isst, sie isst."),
    # --- Lektion 3: Akkusativ
    Q("q_acc_1", "L3", "A1", "accusative_masculine", "mcq", "Ich habe ___ Bruder.", ("einen",),
      ("ein", "einen", "einem", "eine"), "der Bruder is masculine; as object: einen."),
    Q("q_acc_2", "L3", "A1", "accusative_masculine", "gap", "Wir kaufen ___ Tisch. (der)", ("den",),
      explanation="Masculine object: der becomes den."),
    Q("q_acc_3", "L3", "A1", "accusative_masculine", "mcq", "Möchten Sie ___ Kaffee?", ("einen",),
      ("ein", "einen", "eine", "einer"), "der Kaffee: einen Kaffee."),
    Q("q_acc_4", "L3", "A1", "accusative_masculine", "transform", "Correct the sentence: Ich brauche ein Termin.",
      ("Ich brauche einen Termin.",), explanation="der Termin, object: einen Termin."),
    Q("q_acc_5", "L3", "A1", "article_gender", "mcq", "Ich lese ___ Buch. (das Buch)", ("das",),
      ("den", "das", "die", "dem"), "Neuter doesn't change in the accusative: das Buch."),
    # --- Lektion 4: Verb position 2
    Q("q_v2_1", "L4", "A1", "verb_second", "transform", "Correct the sentence: Heute ich lerne Deutsch.",
      ("Heute lerne ich Deutsch.",), explanation="Time first, then the verb, then the subject."),
    Q("q_v2_2", "L4", "A1", "verb_second", "mcq", "Am Wochenende ___ nach München.",
      ("fahren wir",), ("wir fahren", "fahren wir", "fahren", "wir"), "The verb stays in position 2."),
    Q("q_v2_3", "L4", "A1", "verb_second", "transform", "Start with 'Morgen': Ich arbeite bis 18 Uhr.",
      ("Morgen arbeite ich bis 18 Uhr.",), explanation="Morgen + verb + subject."),
    Q("q_v2_4", "L4", "A1", "verb_second", "mcq", "Dann ___ einen Tee.", ("trinke ich",),
      ("ich trinke", "trinke ich", "trinken ich", "ich trinken"), "After 'Dann' the verb comes before the subject."),
    # --- Lektion 5: Perfekt
    Q("q_perf_1", "L5", "A2", "perfekt_sein", "mcq", "Gestern ___ ich ins Kino gegangen.", ("bin",),
      ("habe", "bin", "hat", "ist"), "gehen = movement: sein."),
    Q("q_perf_2", "L5", "A2", "perfekt_sein", "mcq", "Wir ___ Pizza gegessen.", ("haben",),
      ("sind", "haben", "hat", "seid"), "essen has an object and no movement: haben."),
    Q("q_perf_3", "L5", "A2", "perfekt_sein", "transform", "Correct the sentence: Er hat nach Berlin gefahren.",
      ("Er ist nach Berlin gefahren.",), explanation="fahren (movement from A to B): sein."),
    Q("q_perf_4", "L5", "A2", "perfekt_sein", "gap", "Sie ___ zu Hause geblieben. (haben / sein)", ("ist",),
      explanation="bleiben also uses sein: ist geblieben."),
    Q("q_perf_5", "L5", "A2", "perfekt_sein", "mcq", "___ du schon in Deutschland gewesen?", ("Bist",),
      ("Hast", "Bist", "Ist", "Habt"), "sein: bist gewesen."),
    Q("q_perf_6", "L5", "A2", "perfekt_sein", "gap", "Ich ___ um 6 Uhr aufgestanden. (haben / sein)", ("bin",),
      explanation="aufstehen (change of state): sein."),
    # --- Lektion 6: Dativ prepositions
    Q("q_dat_1", "L6", "A2", "dative_preposition", "mcq", "Ich fahre mit ___ Bus.", ("dem",),
      ("der", "den", "dem", "das"), "mit + dative; der Bus: dem Bus."),
    Q("q_dat_2", "L6", "A2", "dative_preposition", "mcq", "Sie kommt aus ___ Türkei.", ("der",),
      ("die", "der", "dem", "den"), "aus + dative; die Türkei: der Türkei."),
    Q("q_dat_3", "L6", "A2", "dative_preposition", "gap", "Ich gehe ___ Arzt. (zu + dem)", ("zum",),
      explanation="zu + dem = zum."),
    Q("q_dat_4", "L6", "A2", "dative_preposition", "transform", "Correct the sentence: Ich wohne bei meine Tante.",
      ("Ich wohne bei meiner Tante.",), explanation="bei + dative; feminine: meiner."),
    Q("q_dat_5", "L6", "A2", "dative_preposition", "mcq", "Seit ___ Jahr lerne ich Deutsch.", ("einem",),
      ("ein", "einen", "einem", "einer"), "seit + dative; das Jahr: einem Jahr."),
    # --- Lektion 7 / 8
    Q("q_haus_1", "L7", "A1", "nach_zu_hause", "mcq", "Um 17 Uhr gehe ich ___ Hause.", ("nach",),
      ("zu", "nach", "in", "bei"), "Direction: nach Hause."),
    Q("q_haus_2", "L7", "A1", "nach_zu_hause", "mcq", "Am Sonntag bleibe ich ___ Hause.", ("zu",),
      ("nach", "zu", "im", "zum"), "Location: zu Hause."),
    Q("q_haus_3", "L7", "A1", "nach_zu_hause", "transform", "Correct the sentence: Ich bin heute nach Hause.",
      ("Ich bin heute zu Hause.",), explanation="Being at home: zu Hause."),
    Q("q_feel_1", "L8", "A2", "dative_feeling", "mcq", "It's cold in here. How do you say 'I am cold'?", ("Mir ist kalt.",),
      ("Ich bin kalt.", "Mir ist kalt.", "Ich habe kalt.", "Mich ist kalt."), "Feelings use the dative: Mir ist kalt."),
    Q("q_feel_2", "L8", "A2", "dative_feeling", "transform", "Say 'I am bored' in German.", ("Mir ist langweilig.",),
      explanation="'Ich bin langweilig' means 'I am boring'."),
    # --- Lektion 11-13 (new)
    Q("q_mod_1", "L11", "A1", "modal_infinitive_end", "transform", "Correct the sentence: Ich kann sprechen Deutsch.",
      ("Ich kann Deutsch sprechen.",), explanation="The infinitive goes to the end."),
    Q("q_mod_2", "L11", "A1", "modal_infinitive_end", "mcq", "Wir müssen morgen früh ___.", ("aufstehen",),
      ("aufstehen", "stehen auf", "aufstehe", "auf stehen"), "Modal + infinitive at the end (stays together)."),
    Q("q_mod_3", "L11", "A1", "modal_infinitive_end", "gap", "___ du mir helfen? (können)", ("kannst",),
      explanation="du kannst."),
    Q("q_sep_1", "L12", "A1", "separable_verb", "transform", "Correct the sentence: Ich aufstehe um 7 Uhr.",
      ("Ich stehe um 7 Uhr auf.",), explanation="Prefix 'auf' goes to the end."),
    Q("q_sep_2", "L12", "A1", "separable_verb", "mcq", "Er ___ seine Mutter ___.", ("ruft ... an",),
      ("anruft ... –", "ruft ... an", "rufen ... an", "an ... ruft"), "anrufen: er ruft ... an."),
    Q("q_sep_3", "L12", "A1", "separable_verb", "transform", "Make a sentence: wir / am Samstag / einkaufen",
      ("Wir kaufen am Samstag ein.", "Am Samstag kaufen wir ein."), explanation="kaufen ... ein."),
    Q("q_sub_1", "L13", "A2", "verb_final_subordinate", "transform",
      "Correct the sentence: Ich bleibe zu Hause, weil ich bin krank.",
      ("Ich bleibe zu Hause, weil ich krank bin.",), explanation="After weil the verb goes to the end."),
    Q("q_sub_2", "L13", "A2", "verb_final_subordinate", "mcq", "Ich glaube, dass der Kurs sehr gut ___.", ("ist",),
      ("ist", "sein", "bin", "sind"), "dass + verb at the end: ist."),
    Q("q_sub_3", "L13", "A2", "verb_final_subordinate", "transform",
      "Combine with 'weil': Ich lerne Deutsch. Ich möchte in Deutschland arbeiten.",
      ("Ich lerne Deutsch, weil ich in Deutschland arbeiten möchte.",),
      explanation="weil ... in Deutschland arbeiten möchte (modal last)."),
    Q("q_sub_4", "L13", "A2", "verb_final_subordinate", "mcq", "Wenn ich Zeit ___, ___ ich ins Kino.", ("habe ... gehe",),
      ("habe ... gehe", "hab ... ich gehe", "habe ... ich gehe", "gehe ... habe"),
      "Subordinate clause first: its verb last, then the main clause starts with the verb."),
    # --- Lektion 15 / 16 / everyday
    Q("q_wech_1", "L15", "A2", "preposition_choice", "mcq", "Das Buch liegt auf ___ Tisch.", ("dem",),
      ("den", "dem", "der", "das"), "Position (Wo?): dative, dem Tisch."),
    Q("q_wech_2", "L15", "A2", "preposition_choice", "mcq", "Ich lege das Buch auf ___ Tisch.", ("den",),
      ("den", "dem", "der", "des"), "Direction (Wohin?): accusative, den Tisch."),
    Q("q_age_1", "L16", "A1", "age_expression", "mcq", "How do you say 'I am 22'?", ("Ich bin 22 Jahre alt.",),
      ("Ich habe 22 Jahre.", "Ich bin 22 Jahre alt.", "Ich habe 22 Jahre alt.", "Mir ist 22 Jahre."), "Age uses sein."),
    Q("q_age_2", "L16", "A1", "age_expression", "gap", "Wie alt ___ du? (sein)", ("bist",), explanation="du bist."),
    Q("q_cap_1", "L1", "A1", "noun_capitalization", "transform", "Write with correct capitals: ich lerne deutsch in der schule.",
      ("Ich lerne Deutsch in der Schule.", "ich lerne Deutsch in der Schule"), explanation="Nouns (and languages as nouns) are capitalised."),
    Q("q_voc_1", "L17", "A2", "vocabulary_choice", "mcq", "Rent including heating is called ...", ("Warmmiete",),
      ("Kaltmiete", "Warmmiete", "Kaution", "Nebenkosten"), "Warmmiete = rent incl. heating/utilities."),
    Q("q_voc_2", "L18", "A2", "vocabulary_choice", "mcq", "Where do you register your new address?", ("Bürgeramt",),
      ("Bürgeramt", "Bahnhof", "Berufsschule", "Krankenkasse"), "You register (anmelden) at the Bürgeramt."),
    Q("q_voc_3", "L14", "A1", "vocabulary_choice", "mcq", "'Es ist halb neun' means ...", ("8:30",),
      ("9:30", "8:30", "9:15", "8:45"), "halb neun = half an hour before nine."),
)

BY_ID = {q.id: q for q in QUESTIONS}

LESSONS = {
    "L2": "Present tense", "L3": "Accusative", "L4": "Word order", "L5": "Perfekt (haben/sein)",
    "L6": "Dative prepositions", "L7": "nach/zu Hause", "L8": "Feelings (mir ist ...)", "L11": "Modal verbs",
    "L12": "Separable verbs", "L13": "weil / dass / wenn", "L15": "Two-way prepositions", "L16": "Age & family",
}
