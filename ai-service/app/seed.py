"""Demo data so the prototype is presentable on first start.

Tenant  : germanleap
Teacher : tch_anna (role teacher)
Tutor   : "Frau Schmidt - German A1/A2" (published, sample course notes ingested)
Students: stu_aarav (has 2 weeks of learning history), stu_priya (fresh - use for the live demo),
          stu_rohan and stu_meera (small history, for the class view)"""
from __future__ import annotations

import logging

from . import db
from .config import BASE_DIR
from .knowledge import ingest
from .memory import store

log = logging.getLogger("leaptutor.seed")

TENANT = "germanleap"
TEACHER = "tch_anna"
DAY = 86400

HISTORY = {
    "stu_aarav": [
        # (days_ago, category, original, corrected, explanation, channel)
        (12, "perfekt_sein", "Ich habe nach Delhi gefahren.", "Ich bin nach Delhi gefahren.",
         "'fahren' is a movement verb, so the Perfekt uses 'bin'.", "chat"),
        (9, "perfekt_sein", "Gestern habe ich ins Kino gegangen.", "Gestern bin ich ins Kino gegangen.",
         "'gehen' is a movement verb, so the Perfekt uses 'bin'.", "speaking"),
        (5, "perfekt_sein", "Wir haben zu spät gekommen.", "Wir sind zu spät gekommen.",
         "'kommen' is a movement verb, so the Perfekt uses 'sind'.", "chat"),
        (2, "perfekt_sein", "Er hat nach Hause gelaufen.", "Er ist nach Hause gelaufen.",
         "'laufen' is a movement verb, so the Perfekt uses 'ist'.", "speaking"),
        (11, "accusative_masculine", "Ich möchte ein Kaffee.", "Ich möchte einen Kaffee.",
         "'Kaffee' is masculine and the object, so 'ein' becomes 'einen'.", "speaking"),
        (4, "accusative_masculine", "Ich habe ein Termin.", "Ich habe einen Termin.",
         "'Termin' is masculine and the object, so 'ein' becomes 'einen'.", "chat"),
        (8, "dative_preposition", "Ich fahre mit die Bahn.", "Ich fahre mit der Bahn.",
         "'mit' always takes the dative: 'die' becomes 'der'.", "chat"),
        (6, "verb_second", "Heute ich lerne Deutsch.", "Heute lerne ich Deutsch.",
         "After 'Heute' at the start, the verb comes 2nd.", "chat"),
    ],
    "stu_rohan": [
        (7, "perfekt_sein", "Ich habe nach Mumbai geflogen.", "Ich bin nach Mumbai geflogen.", "'fliegen' uses sein.", "chat"),
        (3, "verb_second", "Morgen ich arbeite.", "Morgen arbeite ich.", "Verb in position 2.", "speaking"),
        (1, "dative_feeling", "Ich bin kalt.", "Mir ist kalt.", "Use 'mir ist ...' for feelings.", "speaking"),
    ],
    "stu_meera": [
        (6, "perfekt_sein", "Wir haben nach Goa gefahren.", "Wir sind nach Goa gefahren.", "'fahren' uses sein.", "chat"),
        (2, "accusative_masculine", "Ich brauche ein Stuhl.", "Ich brauche einen Stuhl.", "'Stuhl' is masculine.", "chat"),
    ],
}

CORRECT_USES = {"stu_aarav": ["verb_second", "verb_second", "dative_preposition", "nach_zu_hause", "nach_zu_hause"]}


async def seed() -> None:
    if db.query_one("SELECT 1 AS x FROM tutors WHERE tenant_id=?", (TENANT,)):
        return
    log.info("Seeding demo data")
    ts = db.now()
    tutor_id = "tut_demo_german"
    db.execute(
        "INSERT INTO tutors (id,tenant_id,course_id,name,persona,target_language,explain_language,level,tone,"
        "teacher_instructions,allowed_modes,allow_general_knowledge,status,created_by,created_at,updated_at) "
        "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
        (tutor_id, TENANT, "course_german_a2", "Frau Schmidt - German A1/A2",
         "You are modelled on Frau Schmidt, the course teacher: warm, structured, uses Indian learners' examples "
         "(Bengaluru, Delhi, chai, cricket) to make German relatable.",
         "de", "en", "A2", "friendly, patient, encouraging",
         "Our students are Indian learners preparing for nursing and Ausbildung in Germany. Use 'Sie' in roleplays "
         "with officials. Always end with a small task. Never give homework answers directly.",
         db.dumps(["qa", "grammar", "vocab", "practice"]), 1, "published", TEACHER, ts, ts),
    )
    notes = BASE_DIR / "sample_data" / "german_a1_a2_course_notes.md"
    await ingest.ingest_bytes(tenant_id=TENANT, tutor_id=tutor_id, filename=notes.name, data=notes.read_bytes(),
                              title="GermanLeap A1/A2 Course Notes", created_by=TEACHER)

    for student, items in HISTORY.items():
        for days_ago, cat, orig, corr, expl, channel in items:
            store.record_error(tenant_id=TENANT, student_id=student, language="de", category=cat, original=orig,
                               corrected=corr, explanation=expl, channel=channel, ref_id=None, detector="seed",
                               at=ts - days_ago * DAY)
    for student, cats in CORRECT_USES.items():
        for cat in cats:
            store.record_correct_use(tenant_id=TENANT, student_id=student, language="de", category=cat)
