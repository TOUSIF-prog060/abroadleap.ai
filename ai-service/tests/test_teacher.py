"""v0.4: Speaking Room teacher mode (English explanations, German phrases, repeat-after-me correction)."""
import json

from conftest import TUTOR, hdr

from app.speaking import teacher
from app.speaking.engine import _pop_sentences


def _turn(client, user, sid, text, confidence=0.9):
    events = []
    with client.stream("POST", f"/v1/speaking/sessions/{sid}/turns/stream", headers=hdr(user),
                       json={"text": text, "confidence": confidence}) as r:
        assert r.status_code == 200
        name = None
        for line in r.iter_lines():
            if line.startswith("event:"):
                name = line[7:]
            elif line.startswith("data:"):
                events.append((name, json.loads(line[6:])))
    return events


def _start(client, user):
    r = client.post("/v1/speaking/sessions", headers=hdr(user), json={"scenario_id": "teacher", "tutor_id": TUTOR})
    assert r.status_code == 201
    return r.json()


def test_teacher_scenario_is_listed_first_and_bilingual(client):
    first = client.get("/v1/speaking/scenarios", headers=hdr()).json()[0]
    assert first["id"] == "teacher" and first["mode"] == "teacher"
    assert first["speech_lang"] == "en-US" and first["target_lang"] == "de-DE"


def test_teacher_teaches_then_checks_the_repeat(client):
    user = "stu_teacher1"
    sid = _start(client, user)["session_id"]

    ev = _turn(client, user, sid, "How do I say hello in German?")
    done = ev[-1][1]
    assert ev[0][0] == "feedback" and ev[0][1]["pronunciation"] is None
    assert done["practice"] == "Hallo" and done["target_lang"] == "de-DE"
    assert "<de>Hallo</de>" in done["ai_text"]                       # English explanation, German word tagged

    ev = _turn(client, user, sid, "hello")                           # mispronounced: recogniser heard English
    p = ev[0][1]["pronunciation"]
    assert p["target"] == "Hallo" and not p["passed"] and p["attempt"] == 1
    assert ev[-1][1]["practice"] == "Hallo"                          # asked to try again

    ev = _turn(client, user, sid, "Hallo")
    p = ev[0][1]["pronunciation"]
    assert p["passed"] and p["attempt"] == 2
    assert ev[-1][1]["practice"] is None                             # moves on

    rep = client.post(f"/v1/speaking/sessions/{sid}/end", headers=hdr(user)).json()
    assert rep["phrases_learned"] == ["Hallo"] and rep["phrases_to_review"] == []


def test_teacher_moves_on_after_three_tries(client):
    user = "stu_teacher2"
    sid = _start(client, user)["session_id"]
    _turn(client, user, sid, "How do I say excuse me?")
    for n in (1, 2, 3):
        ev = _turn(client, user, sid, "and should")
        assert ev[0][1]["pronunciation"]["attempt"] == n
    assert ev[-1][1]["practice"] is None
    rep = client.post(f"/v1/speaking/sessions/{sid}/end", headers=hdr(user)).json()
    assert rep["phrases_to_review"] == ["Entschuldigung"]


def test_teacher_answers_a_new_question_instead_of_a_repeat(client):
    user = "stu_teacher3"
    sid = _start(client, user)["session_id"]
    _turn(client, user, sid, "How do I say thank you?")
    ev = _turn(client, user, sid, "how do I say good morning please")
    assert ev[0][1]["pronunciation"]["off_topic"]
    assert ev[-1][1]["practice"] == "Guten Morgen"


class _ModelThatReadsThePrompt:
    """Stands in for ChatGPT: records the prompt and answers in the teacher format."""
    name, model = "fake", "fake-model"

    def __init__(self):
        self.prompts = []

    async def stream(self, req, stats):
        self.prompts.append(req.messages[0]["content"])
        for piece in ["For movement you use sein: ", "<de>Ich bin gegangen</de>. ", "Try: <practice>Ich bin gegangen</practice>"]:
            yield piece


def test_teacher_uses_the_course_books_with_a_model(client):
    from app.providers import llm
    fake, before = _ModelThatReadsThePrompt(), llm.get_llm()
    llm.set_llm(fake)
    try:
        user = "stu_teacher4"
        sid = _start(client, user)["session_id"]
        ev = _turn(client, user, sid, "How do I use the Perfekt with sein for verbs of movement?")
    finally:
        llm.set_llm(before)
    assert ev[0][1]["sources"], "expected course material hits from the seeded course notes"
    assert "<source" in fake.prompts[0] and "FIRST explain in English" in fake.prompts[0]
    assert ev[-1][1]["practice"] == "Ich bin gegangen"


def test_offline_teacher_does_not_claim_to_use_books(client):
    user = "stu_teacher7"
    sid = _start(client, user)["session_id"]
    ev = _turn(client, user, sid, "How do I use the Perfekt with sein for verbs of movement?")
    assert ev[0][1]["sources"] == []


def test_teacher_rejects_unknown_books(client):
    r = client.post("/v1/speaking/sessions", headers=hdr("stu_teacher5"),
                    json={"scenario_id": "teacher", "tutor_id": "tut_nope"})
    assert r.status_code == 404


def test_roleplay_scenarios_still_german_only(client):
    sc = {s["id"]: s for s in client.get("/v1/speaking/scenarios", headers=hdr()).json()}
    assert sc["baeckerei"]["mode"] == "roleplay" and sc["baeckerei"]["speech_lang"] == "de-DE"


def test_sentence_split_never_cuts_inside_german_tags():
    out, rest = _pop_sentences("Say this: <de>Guten Tag! Wie geht's?</de> Then try it. ", keep_tags=True)
    assert out == ["Say this: <de>Guten Tag! Wie geht's?</de> Then try it."] and rest == ""
    out, _ = _pop_sentences("Now you try: <practice>Hallo</practice>", final=True, keep_tags=True)
    assert out == ["Now you try: <practice>Hallo</practice>"]


def test_markup_cleaning():
    assert teacher.clean_markup("**Say** <b>it</b>: <de>Hallo</de>") == "Say it: <de>Hallo</de>"
    assert teacher.last_practice("x <practice>Guten  Morgen</practice>") == "Guten Morgen"


def test_english_explanation_comes_before_the_german(client):
    user = "stu_teacher6"
    sid = _start(client, user)["session_id"]
    done = _turn(client, user, sid, "How do I order a coffee in German?")[-1][1]
    text = done["ai_text"]
    assert text.index("<de>") > 0 and not text.startswith("<")          # English first, then German
    assert done["practice"] == "Einen Kaffee, bitte"


def test_phrasebook_is_consistent():
    from app.speaking import offline_teacher as ot
    assert len(ot.PHRASES) >= 100 and len(ot.BY_ID) == len(ot.PHRASES)
    for p in ot.PHRASES:
        assert not p.next or p.next in ot.BY_ID, p.id
        assert len(p.de.split()) <= 6 and "<" not in p.de + p.intro, p.id


def _lesson():
    """Talk to the offline teacher the way the engine does (attempt check -> reply -> next target)."""
    from app.speaking import offline_teacher as ot
    from app.speaking.engine import pronunciation_check
    state = {}

    def say(text):
        att = None
        if state.get("target"):
            att = teacher.evaluate(state["target"], text, pronunciation_check(state["target"], text, 0.8),
                                   state.get("attempts", 0))
            state["attempts"] = 0 if (att.passed or att.gave_up or att.off_topic) else att.number
        r = ot.reply(text, att, state)
        state["target"] = teacher.last_practice(r)
        return r, state["target"]
    return say


def test_offline_teacher_understands_garbled_speech():
    say = _lesson()
    assert say("How do i will See i want to buy a dress in Germany.")[1] == "Ich möchte ein Kleid kaufen"
    say2 = _lesson()
    assert say2("How do we see good about morning in German?")[1] == "Guten Morgen"
    say3 = _lesson()
    assert say3("I would like a coffee, how do I say that?")[1] in ("Einen Kaffee, bitte", "Ich möchte einen Kaffee")


def test_offline_teacher_converses_like_a_person():
    say = _lesson()
    r, target = say("How are you?")
    assert r.startswith("I'm doing great") and target == "Mir geht es gut, danke"
    # "too hard" while a phrase is pending: break it down word by word, no try used up
    r, target = say("this is so hard")
    assert "word by word" in r and target == "Mir geht es gut, danke"
    assert "doing better than you think" in _lesson()("this is so hard")[0]   # nothing pending: encouragement
    assert "What would you like to learn" in say("Hi Anna")[0]
    assert "AI German teacher" in say("who are you")[0]
    assert "<de>Tschüss</de>" in say("bye")[0]


def test_offline_teacher_offers_the_next_phrase():
    say = _lesson()
    say("how do I order a coffee")
    r, _ = say("Einen Kaffee bitte")
    assert "You said <de>Einen Kaffee, bitte</de> clearly" in r and "Just say yes" in r
    assert say("yes")[1] == "Ich möchte bitte zahlen"


def test_again_repeats_instead_of_failing():
    say = _lesson()
    say("how do I say good morning")
    r, target = say("again")
    assert r.startswith("Of course") and target == "Guten Morgen"


def test_meaning_lookup_and_honest_unknown():
    say = _lesson()
    r, target = say("what does Entschuldigung mean")
    assert '"excuse me"' in r and target == "Entschuldigung"
    assert "can't build that one in offline mode" in _lesson()("how do I say quantum physics")[0]


def test_teacher_prompt_has_the_lesson_flow():
    p = teacher.TEACHER_SYSTEM
    assert p.index("FIRST explain in English") < p.index("THEN say the German phrase") < p.index("{attempt}")
