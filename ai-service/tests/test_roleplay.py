"""v0.6: roleplay understanding (goals, intents, recognition alternatives), offline partner, real-metrics report."""
from conftest import hdr

from app.speaking import roleplay
from app.speaking.scenarios import SCENARIOS


def _talk(sid, lines):
    sc = SCENARIOS[sid]
    goals, state, out = {g.id: False for g in sc.goals}, {}, []
    for step, line in enumerate(lines, 1):
        text, alts = line if isinstance(line, tuple) else (line, [])
        u = roleplay.understand(sc, goals, text, alts)
        for g in u.newly:
            goals[g] = True
        out.append((u, roleplay.offline_reply(sc, goals, u, state, step)))
    return goals, out


def test_goals_without_punctuation_umlauts_or_digits():
    goals, _ = _talk("bahnhof", ["ich mochte nach berlin fahren", "morgen um neun uhr", "hin und zuruck",
                                 "von welchem gleis fahrt der zug"])
    assert all(goals.values())
    goals, _ = _talk("restaurant", ["ist das vegetarisch"])            # a question without "?"
    assert goals["ask"]


def test_order_without_ich_moechte_counts():
    goals, out = _talk("baeckerei", ["zwei brötchen bitte"])
    assert goals["order"] and out[0][1].startswith("Brötchen, sehr gern")


def test_english_and_stuck_get_a_sentence_to_say():
    _, out = _talk("restaurant", ["hello I want water"])
    assert out[0][0].english and "Ich hätte gern ein Wasser" in out[0][1]
    _, out = _talk("bahnhof", ["ich möchte nach Berlin fahren", "ich weiß nicht"])
    assert out[1][0].stuck and "Morgen um 10 Uhr" in out[1][1]


def test_repeat_request_is_not_a_question_goal():
    goals, out = _talk("restaurant", ["wie bitte"])
    assert not goals["ask"] and out[0][1].startswith("Natürlich, noch einmal langsam")


def test_best_recognition_alternative_wins():
    sc = SCENARIOS["baeckerei"]
    # the recogniser's first guess ("Boot", boat) makes no sense at a bakery; its second guess does
    u = roleplay.understand(sc, {g.id: False for g in sc.goals}, "ich hätte gern ein Boot", ["ich hätte gern ein Brot"])
    assert u.text == "ich hätte gern ein Brot" and "order" in u.newly


def test_no_greeting_request_after_ordering():
    _, out = _talk("baeckerei", ["ich möchte ein brötchen", "ja"])
    assert "Sagen Sie zuerst Hallo" not in out[1][1]


def test_capitalisation_is_not_a_spoken_mistake():
    _, out = _talk("restaurant", ["ich hätte gern ein wasser"])
    assert not out[0][0].errors


def test_report_has_real_metrics(client):
    user = "stu_metrics1"
    sid = client.post("/v1/speaking/sessions", headers=hdr(user), json={"scenario_id": "restaurant"}).json()["session_id"]
    turns = [("guten abend", 900, 1200), ("hello I want water", 1500, 3000),
             ("gestern ich habe nach Berlin gefahren", 2400, 2000), ("die rechnung bitte", 1200, 800)]
    for text, speech, wait in turns:
        r = client.post(f"/v1/speaking/sessions/{sid}/turns", headers=hdr(user),
                        json={"text": text, "confidence": 0.8, "speech_ms": speech, "wait_ms": wait})
        assert r.status_code == 200
    rep = client.post(f"/v1/speaking/sessions/{sid}/end", headers=hdr(user)).json()
    m = rep["metrics"]
    assert m["mistakes"] == 2 and {t["category"] for t in m["by_type"]} == {"verb_second", "perfekt_sein"}
    assert m["error_free_turns"] == 3 and m["english_turns"] == 1 and m["goals_done"] == 1
    assert m["avg_response_s"] == 1.8 and m["words_per_minute"] > 0
    assert 0 < rep["score"]["overall"] <= 100 and set(rep["score"]["components"]) == {"accuracy", "goals", "fluency", "german"}
    assert rep["turn_review"][2]["mistakes"] and rep["turn_review"][1]["english"]
    assert any(f["what"].startswith("Goal not reached") for f in rep["fix_next"])
    # second session of the same scene compares with the first
    sid2 = client.post("/v1/speaking/sessions", headers=hdr(user), json={"scenario_id": "restaurant"}).json()["session_id"]
    client.post(f"/v1/speaking/sessions/{sid2}/turns", headers=hdr(user), json={"text": "ein Wasser bitte"})
    rep2 = client.post(f"/v1/speaking/sessions/{sid2}/end", headers=hdr(user)).json()
    assert rep2["score"]["previous"] == rep["score"]["overall"]


def test_new_scenarios_are_listed():
    ids = set(SCENARIOS)
    assert {"hotel", "weg", "apotheke", "kollegen"} <= ids and len([s for s in SCENARIOS.values() if s.mode == "roleplay"]) == 12
    assert all(g.say for s in SCENARIOS.values() for g in s.goals)
