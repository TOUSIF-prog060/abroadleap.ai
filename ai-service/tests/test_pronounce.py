"""v0.5: pronunciation engine (alignment, phonetic matching, sound diagnosis) and the correction layer."""
import json

from conftest import TUTOR, hdr

from app.speaking import teacher
from app.speaking.pronounce import check, cologne


def _status(target, heard, alts=None):
    return {w["word"]: w["status"] for w in check(target, heard, 0.8, alts)["words"]}


def test_recognition_noise_is_not_a_mistake():
    assert set(_status("Entschuldigung", "ent schuldigung").values()) == {"ok"}      # split word
    assert set(_status("Guten Morgen", "gutenmorgen").values()) == {"ok"}           # joined words
    assert set(_status("Zwei Kaffee", "2 kaffee").values()) == {"ok"}               # digits
    assert set(_status("Einen Kaffee, bitte", "einen kaffe bitte").values()) == {"ok"}  # spelling, same sound
    assert set(_status("Danke", "danke schön").values()) == {"ok"}                  # extra words


def test_wrong_sounds_are_caught_and_diagnosed():
    assert _status("Hallo", "hello")["hallo"] == "close"
    assert _status("Einen Kaffee, bitte", "einen coffee bitte")["kaffee"] == "close"
    c = check("Ich suche ein Kleid", "ish suche ein kleid", 0.8)["corrections"][0]
    assert c["word"] == "ich" and c["heard"] == "ish" and c["sound"] == "ch" and "hiss" in c["tip"]
    assert check("Buch", "buck", 0.8)["corrections"][0]["sound"] == "ch"
    assert check("Danke", "dank", 0.8)["corrections"][0]["sound"] == "final e"
    assert check("Wie geht es dir", "vie geht es dir", 0.8)["corrections"][0]["sound"] == "w"


def test_best_alternative_wins():
    r = check("Ich suche ein Kleid", "is suche eine kleid", 0.7, ["ich suche ein kleid"])
    assert r["heard"] == "ich suche ein kleid" and r["word_accuracy"] == 100


def test_cologne_phonetics():
    assert cologne("Kaffee") == cologne("Kaffe") and cologne("Meier") == cologne("Mayer")


def test_first_try_must_be_right_then_one_slip_is_ok():
    chk = check("Ich suche ein Kleid", "ish suche ein kleid", 0.8)
    assert not teacher.evaluate("Ich suche ein Kleid", "ish suche ein kleid", chk, 0).passed
    assert teacher.evaluate("Ich suche ein Kleid", "ish suche ein kleid", chk, 1).passed


def test_correction_layer_says_what_it_heard(client):
    user = "stu_pron1"
    sid = client.post("/v1/speaking/sessions", headers=hdr(user),
                      json={"scenario_id": "teacher", "tutor_id": TUTOR}).json()["session_id"]

    def turn(text, alternatives=()):
        with client.stream("POST", f"/v1/speaking/sessions/{sid}/turns/stream", headers=hdr(user),
                           json={"text": text, "confidence": 0.8, "alternatives": list(alternatives)}) as r:
            ev = [json.loads(line[6:]) for line in r.iter_lines() if line.startswith("data:")]
        return ev[0], ev[-1]

    turn("how do I say hello")
    fb, done = turn("hello")
    assert fb["pronunciation"]["corrections"][0]["heard"] == "hello"
    assert 'I heard "hello", but it should be <de>Hallo</de>' in done["ai_text"]
    assert done["practice"] == "Hallo"
    fb, done = turn("hollow", alternatives=["hallo"])          # the recogniser's 2nd guess was right
    assert fb["pronunciation"]["passed"] and done["practice"] is None
