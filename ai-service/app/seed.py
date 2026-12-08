"""Demo / practice data.

The history is NOT hand-written database rows: every chat, speaking session and test below is run through
the real engines (tutor turn, speaking turn, test grading) in fast offline mode, then back-dated across the last
two weeks. So the Learner Memory, journeys, conversation lists and class insights are exactly what real
usage produces.

Tenant  : germanleap                  Teacher : tch_anna
Tutor   : tut_demo_german (course notes A1-A2 + Ausbildung guide)
Students: stu_aarav  - A2, rich 2-week history across chat, speaking and tests
          stu_priya  - brand new (use her for the live demo)
          stu_rohan  - B1, preparing a nursing Ausbildung interview
          stu_meera, stu_sneha, stu_karan, stu_fatima, stu_arjun - smaller histories for Class Insights"""
from __future__ import annotations

import logging

from . import consent, db
from .assessment import engine as tests
from .assessment.bank import BY_ID, QUESTIONS
from .config import BASE_DIR
from .knowledge import ingest
from .providers import llm
from .security import Identity
from .speaking import engine as speaking
from .tutor import engine as tutor_engine

log = logging.getLogger("leaptutor.seed")

TENANT = "germanleap"
ACADLEAP_TENANT = "acadleap"
TEACHER = "tch_anna"
TUTOR_ID = "tut_demo_german"
HOUR = 3600
DAY = 86400

# (student, days_ago, kind, payload)
#   chat:     list of learner messages
#   speaking: (scenario_id, list of learner turns)
#   test:     (lesson, list of True/False per question = answered correctly?)
SCRIPT: list[tuple[str, float, str, object]] = [
    # ---- Aarav: A2, Perfekt + accusative + word order
    ("stu_aarav", 13, "chat", ["Hallo! Ich habe 23 Jahre und ich komme aus Bengaluru.",
                               "When do I use sein in the Perfekt?",
                               "Gestern ich habe nach Mysore gefahren."]),
    ("stu_aarav", 11, "speaking", ("baeckerei", ["Guten Morgen!", "Ich möchte ein Kaffee und zwei Brötchen, bitte.",
                                                 "Was kostet das?", "Das ist alles, tschüss!"])),
    ("stu_aarav", 9, "test", ("L5", [False, True, False, True, False, True])),
    ("stu_aarav", 7, "chat", ["Explain the dative prepositions",
                              "Ich fahre mit die Bahn zur Arbeit.",
                              "Ich fahre mit der Bahn zur Arbeit."]),
    ("stu_aarav", 5, "speaking", ("arzttermin", ["Guten Tag, mein Name ist Aarav Sharma.",
                                                 "Ich brauche ein Termin, weil ich habe Fieber.",
                                                 "Donnerstag um 15 Uhr passt gut.",
                                                 "Ich bin bei der TK versichert."])),
    ("stu_aarav", 3, "chat", ["Wir haben zu spät gekommen.", "Heute ich lerne Modalverben.",
                              "Ich kann sprechen ein bisschen Deutsch."]),
    ("stu_aarav", 1, "test", ("L3", [True, False, True, False, True])),
    ("stu_aarav", 0.1, "speaking", ("free_talk", ["Mir geht es gut, danke!",
                                                  "Am Wochenende ich habe Cricket gespielt.",
                                                  "Ich bin nach Hause gegangen und habe gekocht."])),
    # ---- Rohan: B1, Ausbildung interview
    ("stu_rohan", 8, "chat", ["Ich interessiere mich für die Pflege, weil ich will Menschen helfen.",
                              "Ich habe ein Praktikum im Krankenhaus gemacht."]),
    ("stu_rohan", 4, "speaking", ("ausbildung_interview", [
        "Guten Tag! Ich heiße Rohan, ich bin 24 Jahre alt und komme aus Pune.",
        "Ich möchte die Ausbildung machen, weil ich gern mit Menschen arbeite.",
        "Ich habe ein Praktikum im Altenheim gemacht.", "Wann beginnt die Ausbildung?"])),
    ("stu_rohan", 2, "test", ("L13", [False, True, False, True])),
    ("stu_rohan", 1, "chat", ["Morgen ich arbeite im Krankenhaus.", "Ich bin kalt, ich gehe zu Hause.",
                              "Is B1 enough for the nursing Ausbildung?"]),
    # ---- Meera
    ("stu_meera", 6, "chat", ["Wir haben nach Goa gefahren.", "Ich brauche ein Stuhl für mein Zimmer."]),
    ("stu_meera", 3, "speaking", ("wohnung", ["Hallo, ich heiße Meera und ich studiere Informatik.",
                                              "Wie hoch ist die Miete?", "Ab wann ist das Zimmer frei?",
                                              "Gibt es einen Putzplan in der Küche?"])),
    ("stu_meera", 1, "test", ("L3", [True, True, False, True, True])),
    # ---- Sneha: A1 beginner
    ("stu_sneha", 5, "chat", ["Hallo, ich heiße Sneha. Ich habe 19 Jahre.",
                              "ich lerne deutsch und ich trinke gern tee."]),
    ("stu_sneha", 2, "speaking", ("restaurant", ["Guten Abend!", "Ich möchte ein Wasser und ein Salat, bitte.",
                                                 "Ist das Gericht vegetarisch?", "Die Rechnung, bitte!"])),
    ("stu_sneha", 1, "test", ("L2", [True, False, True, True, False])),
    # ---- Karan
    ("stu_karan", 7, "chat", ["Ich aufstehe um 6 Uhr und dann frühstücke ich.", "Er anruft seine Mutter jeden Tag."]),
    ("stu_karan", 4, "speaking", ("bahnhof", ["Guten Tag, ich möchte nach Berlin fahren.", "Morgen um 10 Uhr.",
                                              "Hin und zurück, bitte.", "Von welchem Gleis fährt der Zug ab?"])),
    ("stu_karan", 2, "test", ("L12", [False, True, False])),
    # ---- Fatima
    ("stu_fatima", 3, "speaking", ("anmeldung", ["Guten Morgen, ich möchte mich anmelden.",
                                                 "Hier ist mein Reisepass und die Wohnungsgeberbestätigung.",
                                                 "Meine Adresse ist Lindenstraße 5, 80331 München.",
                                                 "Können Sie das bitte langsamer sagen?"])),
    ("stu_fatima", 1, "chat", ["Ich weiß, dass ich muss einen Termin machen.", "Wo ist das Bürgeramt?"]),
    # ---- Arjun
    ("stu_arjun", 2, "chat", ["Ich habe gestern nach Hause gelaufen.", "Dann ich habe Pizza gegessen."]),
    ("stu_arjun", 1, "test", ("L4", [True, False, True, False])),
]

ESCALATE = {("stu_rohan", 1): "Is B1 enough for the nursing Ausbildung?"}


def _student(student_id: str) -> Identity:
    return Identity(TENANT, student_id, "student")


def _wrong_answer(q) -> str:
    if q.kind == "mcq":
        return next(o for o in q.options if o not in q.accept)
    if q.kind == "transform" and ":" in q.prompt:
        return q.prompt.split(":", 1)[1].strip()
    return "weiß nicht"


def _shift(sql_ids: list[tuple[str, str, list[str]]], offset: float) -> None:
    """Move rows back in time: (table, id column, ids)."""
    cols = {"conversations": ("created_at", "last_message_at"), "messages": ("created_at",),
            "learner_errors": ("created_at",), "speaking_sessions": ("started_at", "ended_at"),
            "speaking_turns": ("created_at",), "assessment_attempts": ("started_at", "submitted_at"),
            "drills": ("created_at",), "tutor_escalations": ("created_at",)}
    for table, id_col, ids in sql_ids:
        if not ids:
            continue
        sets = ", ".join(f"{c} = CASE WHEN {c} IS NULL THEN NULL ELSE {c} - ? END" for c in cols[table])
        db.execute(f"UPDATE {table} SET {sets} WHERE {id_col} IN ({','.join('?' * len(ids))})",
                   [offset] * len(cols[table]) + ids)


async def _run_chat(student: str, messages: list[str], offset: float) -> None:
    ident = _student(student)
    conv_id = None
    for text in messages:
        async for ev in tutor_engine.run_turn(ident, TUTOR_ID, text, conv_id):
            if ev["event"] == "meta":
                conv_id = ev["conversation_id"]
    question = ESCALATE.get((student, round(offset / DAY)))
    esc = [tutor_engine.ask_teacher(ident, TUTOR_ID, conv_id, question)] if question else []
    msg_ids = [r["id"] for r in db.query("SELECT id FROM messages WHERE conversation_id=?", (conv_id,))]
    _shift([("conversations", "id", [conv_id]), ("messages", "id", msg_ids),
            ("learner_errors", "ref_id", msg_ids), ("tutor_escalations", "id", esc)], offset)


async def _run_speaking(student: str, scenario: str, turns: list[str], offset: float) -> None:
    ident = _student(student)
    if not consent.active(TENANT, student):  # demo students with a speaking history agreed to voice processing
        consent.grant(ident, consent.VOICE, consent.CURRENT_VERSION[consent.VOICE], "self")
    sid = speaking.start_session(ident, scenario)["session_id"]
    for text in turns:
        await speaking.learner_turn(ident, sid, text, 0.82 + (hash(text) % 15) / 100)
    speaking.end_session(ident, sid)
    turn_ids = [r["id"] for r in db.query("SELECT id FROM speaking_turns WHERE session_id=?", (sid,))]
    _shift([("speaking_sessions", "id", [sid]), ("speaking_turns", "id", turn_ids),
            ("learner_errors", "ref_id", turn_ids)], offset)


def _run_test(student: str, lesson: str, pattern: list[bool], offset: float) -> None:
    ident = _student(student)
    att = tests.start(ident, "lesson", lesson=lesson)
    answers = {}
    for q, ok in zip(att["questions"], pattern + [True] * 20):
        bq = BY_ID[q["id"]]
        answers[q["id"]] = bq.accept[0] if ok else _wrong_answer(bq)
    tests.submit(ident, att["attempt_id"], answers)
    _shift([("assessment_attempts", "id", [att["attempt_id"]]),
            ("learner_errors", "ref_id", [att["attempt_id"]])], offset)


async def seed() -> None:
    # AcadLeap teaches under-18 learners: voice needs a parent's / guardian's consent (tenant id to confirm)
    db.execute("INSERT OR IGNORE INTO tenant_settings (tenant_id, voice_requires_guardian_consent, updated_at) "
               "VALUES (?,?,?)", (ACADLEAP_TENANT, 1, db.now()))
    if db.query_one("SELECT 1 AS x FROM tutors WHERE tenant_id=?", (TENANT,)):
        return
    log.info("Seeding demo data (runs the real engines in fast offline mode)...")
    ts = db.now()
    db.execute(
        "INSERT INTO tutors (id,tenant_id,course_id,name,persona,target_language,explain_language,level,tone,"
        "teacher_instructions,allowed_modes,allow_general_knowledge,status,created_by,created_at,updated_at) "
        "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
        (TUTOR_ID, TENANT, "course_german_a2", "Frau Schmidt - German A1/A2",
         "You are modelled on Frau Schmidt, the course teacher: warm, structured, uses Indian learners' examples "
         "(Bengaluru, Delhi, chai, cricket) to make German relatable.",
         "de", "en", "A2", "friendly, patient, encouraging",
         "Our students are Indian learners preparing for nursing and Ausbildung in Germany. Use 'Sie' in roleplays "
         "with officials. Always end with a small task. Never give homework answers directly.",
         db.dumps(["qa", "grammar", "vocab", "practice"]), 1, "published", TEACHER, ts, ts),
    )
    for fname, title in (("german_a1_a2_course_notes.md", "GermanLeap A1/A2 Course Notes"),
                         ("ausbildung_and_life_in_germany.md", "Ausbildung & Life in Germany Guide")):
        path = BASE_DIR / "sample_data" / fname
        await ingest.ingest_bytes(tenant_id=TENANT, tutor_id=TUTOR_ID, filename=path.name, data=path.read_bytes(),
                                  title=title, created_by=TEACHER)

    previous = llm.get_llm()
    llm.set_llm(llm.OfflineProvider(delay_s=0))  # deterministic + fast, whatever model is configured
    try:
        for student, days_ago, kind, payload in sorted(SCRIPT, key=lambda x: -x[1]):  # oldest first
            offset = days_ago * DAY
            if kind == "chat":
                await _run_chat(student, payload, offset)
            elif kind == "speaking":
                await _run_speaking(student, payload[0], payload[1], offset)
            elif kind == "test":
                _run_test(student, payload[0], payload[1], offset)
    finally:
        llm.set_llm(previous)

    # Skill timestamps follow the back-dated evidence.
    db.execute(
        "UPDATE skill_memory SET last_error_at = (SELECT MAX(e.created_at) FROM learner_errors e "
        " WHERE e.tenant_id=skill_memory.tenant_id AND e.student_id=skill_memory.student_id "
        " AND e.category=skill_memory.category), next_review_at = MIN(next_review_at, ?) WHERE tenant_id=?",
        (db.now(), TENANT))
    db.execute("DELETE FROM usage_events WHERE tenant_id=?", (TENANT,))  # seeding isn't real usage
    n = db.query_one("SELECT COUNT(*) AS n FROM learner_errors WHERE tenant_id=?", (TENANT,))["n"]
    log.info("Seed complete: %d sessions, %d memory entries, %d test questions in bank", len(SCRIPT), n,
             len(QUESTIONS))
