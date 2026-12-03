"""Golden set for the German rule detector. A false positive (correcting a correct sentence) is a bug."""
import pytest

from app.memory.rules_de import corrected_text, detect

ERRORS = [
    ("Ich habe nach Berlin gefahren.", "perfekt_sein", "Ich bin nach Berlin gefahren."),
    ("Wir haben ins Kino gegangen.", "perfekt_sein", "Wir sind ins Kino gegangen."),
    ("Heute ich gehe zur Schule.", "verb_second", "Heute gehe ich zur Schule."),
    ("Am Wochenende wir fahren nach München.", "verb_second", "Am Wochenende fahren wir nach München."),
    ("Ich fahre mit die Bahn.", "dative_preposition", "Ich fahre mit der Bahn."),
    ("Ich möchte ein Kaffee.", "accusative_masculine", "Ich möchte einen Kaffee."),
    ("Ich gehe zu Hause.", "nach_zu_hause", "Ich gehe nach Hause."),
    ("Sie bleibt nach Hause.", "nach_zu_hause", "Sie bleibt zu Hause."),
    ("Ich bin kalt.", "dative_feeling", "Mir ist kalt."),
    ("Ich lerne deutsch.", "noun_capitalization", "Ich lerne Deutsch."),
    ("Ich weiß, dass er hat keine Zeit.", "verb_final_subordinate", "Ich weiß, dass er keine Zeit hat."),
    ("Ich lerne Deutsch, weil ich will in Deutschland arbeiten.", "verb_final_subordinate",
     "Ich lerne Deutsch, weil ich in Deutschland arbeiten will."),
    ("Ich aufstehe um 7 Uhr.", "separable_verb", "Ich stehe um 7 Uhr auf."),
    ("Er anruft seine Mutter.", "separable_verb", "Er ruft seine Mutter an."),
    ("Ich kann sprechen Deutsch.", "modal_infinitive_end", "Ich kann Deutsch sprechen."),
    ("Ich habe 22 Jahre.", "age_expression", "Ich bin 22 Jahre alt."),
]

CORRECT = [
    "Ich bin nach Berlin gefahren.",
    "Ich habe das Auto gefahren.",
    "Heute gehe ich zur Schule.",
    "Ich fahre mit dem Bus zur Arbeit.",
    "Ich möchte einen Kaffee.",
    "Ich bin kalt, ich gehe nach Hause.".replace("Ich bin kalt", "Mir ist kalt"),
    "Ich habe einen Bruder und eine Schwester.",
    "What is the accusative?",
    "Morgen er gehen zur Schule.",  # conjugation error too: rules must not produce "Morgen gehen er"
    "Ich lerne Deutsch, weil ich in Deutschland arbeiten will.",
    "Ich weiß, dass sie kommt.",
    "Weil ich früh aufstehe, bin ich müde.",
    "Ich stehe um 7 Uhr auf.",
    "Ich muss früh aufstehen.",
    "Ich kann gut schwimmen.",
    "Ich möchte essen und trinken.",
    "Ich bin 22 Jahre alt.",
    "Ich habe zwei Brüder.",
]


@pytest.mark.parametrize("text,category,fixed", ERRORS)
def test_detects_error(text, category, fixed):
    cats = [f.category for f in detect(text) if f.kind == "error"]
    assert category in cats
    assert corrected_text(text) == fixed


@pytest.mark.parametrize("text", CORRECT)
def test_no_false_positive(text):
    assert [f for f in detect(text) if f.kind == "error"] == []


def test_detects_correct_use():
    kinds = {(f.kind, f.category) for f in detect("Ich bin nach Berlin gefahren.")}
    assert ("correct", "perfekt_sein") in kinds


def test_multiple_errors_one_sentence():
    text = "Gestern ich habe nach Berlin gefahren und ich möchte ein Kaffee."
    cats = {f.category for f in detect(text) if f.kind == "error"}
    assert {"perfekt_sein", "verb_second", "accusative_masculine"} <= cats
    assert corrected_text(text) == "Gestern bin ich nach Berlin gefahren und ich möchte einen Kaffee."
