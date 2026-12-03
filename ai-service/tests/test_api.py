"""End-to-end API tests in offline mode (same code paths a real model uses, except generation)."""
from conftest import TUTOR, hdr


def test_health(client):
    r = client.get("/v1/health").json()
    assert r["status"] == "ok" and r["llm"]["provider"] == "offline"


def test_tenant_isolation(client):
    # Another tenant cannot see or use this tenant's tutor, even as a teacher.
    assert client.get(f"/v1/tutors/{TUTOR}", headers=hdr("x", "teacher", "other_tenant")).status_code == 404
    r = client.post(f"/v1/tutors/{TUTOR}/chat/sync", headers=hdr("x", "student", "other_tenant"),
                    json={"message": "Hallo"})
    assert r.status_code == 404
    assert client.get(f"/v1/tutors/{TUTOR}/search?q=Perfekt", headers=hdr("x", "teacher", "other_tenant")).status_code == 404


def test_students_cannot_read_each_other(client):
    assert client.get("/v1/memory/stu_aarav/profile", headers=hdr("stu_priya")).status_code == 403
    assert client.get("/v1/memory/stu_aarav/profile", headers=hdr("tch_anna", "teacher")).status_code == 200


def test_student_cannot_manage_tutor(client):
    assert client.patch(f"/v1/tutors/{TUTOR}", headers=hdr(), json={"level": "B2"}).status_code == 403
    assert client.post("/v1/tutors", headers=hdr(), json={"name": "x"}).status_code == 403


def test_grounded_answer_has_citation(client):
    r = client.post(f"/v1/tutors/{TUTOR}/chat/sync", headers=hdr(),
                    json={"message": "When do I use sein in the Perfekt?"}).json()
    assert r["grounded"] is True
    assert r["citations"] and "Perfekt" in r["citations"][0]["section"]


def test_off_topic_is_not_grounded(client):
    r = client.post(f"/v1/tutors/{TUTOR}/chat/sync", headers=hdr(),
                    json={"message": "What is the capital of France?"}).json()
    assert r["grounded"] is False
    assert r["citations"] == []


def test_mistake_flows_into_memory_and_drills(client):
    user = "stu_test_memory"
    r = client.post(f"/v1/tutors/{TUTOR}/chat/sync", headers=hdr(user),
                    json={"message": "Ich habe nach Hause gegangen."}).json()
    assert r["detected_errors"][0]["category"] == "perfekt_sein"
    assert "bin nach Hause gegangen" in r["reply"]

    prof = client.get(f"/v1/memory/{user}/profile", headers=hdr(user)).json()
    skill = next(s for s in prof["skills"] if s["category"] == "perfekt_sein")
    assert skill["error_count"] == 1 and skill["due_for_review"]

    drills = client.post(f"/v1/memory/{user}/drills", headers=hdr(user), json={"count": 3}).json()["drills"]
    personal = next(d for d in drills if d["personal"])
    assert "Ich habe nach Hause gegangen." in personal["prompt"]
    res = client.post(f"/v1/memory/{user}/drills/{personal['id']}/answer", headers=hdr(user),
                      json={"answer": "Ich bin nach Hause gegangen"}).json()
    assert res["correct"] is True and res["mastery"] > skill["mastery"]


def test_teacher_preview_not_saved_to_memory(client):
    client.post(f"/v1/tutors/{TUTOR}/chat/sync", headers=hdr("tch_anna", "teacher"),
                json={"message": "Ich möchte ein Kaffee.", "preview": True})
    prof = client.get("/v1/memory/tch_anna/profile", headers=hdr("tch_anna", "teacher")).json()
    assert prof["total_errors"] == 0


def test_streaming_events(client):
    with client.stream("POST", f"/v1/tutors/{TUTOR}/chat", headers=hdr(),
                       json={"message": "Ich bin kalt."}) as r:
        body = "".join(r.iter_text())
    assert body.index("event: meta") < body.index("event: token") < body.index("event: done")
    assert "dative_feeling" in body


def test_speaking_session(client):
    user = "stu_test_speak"
    s = client.post("/v1/speaking/sessions", headers=hdr(user), json={"scenario_id": "baeckerei"}).json()
    sid = s["session_id"]
    for text in ["Guten Morgen!", "Ich möchte ein Kaffee, bitte.", "Was kostet das?", "Das ist alles, tschüss!"]:
        t = client.post(f"/v1/speaking/sessions/{sid}/turns", headers=hdr(user), json={"text": text, "confidence": 0.9}).json()
    assert t["scene_complete"] is True
    rep = client.post(f"/v1/speaking/sessions/{sid}/end", headers=hdr(user)).json()
    assert len(rep["goals_completed"]) == 4
    assert rep["corrections"][0]["better"].startswith("Ich möchte einen Kaffee")
    prof = client.get(f"/v1/memory/{user}/profile", headers=hdr(user)).json()
    assert "speaking" in prof["skills"][0]["seen_in"]


def test_other_student_cannot_use_session(client):
    s = client.post("/v1/speaking/sessions", headers=hdr("stu_a"), json={"scenario_id": "free_talk"}).json()
    r = client.post(f"/v1/speaking/sessions/{s['session_id']}/turns", headers=hdr("stu_b"), json={"text": "Hallo"})
    assert r.status_code == 404


def test_escalation_roundtrip(client):
    r = client.post(f"/v1/tutors/{TUTOR}/chat/sync", headers=hdr(), json={"message": "Is the exam on Friday?"}).json()
    esc = client.post(f"/v1/tutors/{TUTOR}/ask-teacher", headers=hdr(),
                      json={"conversation_id": r["conversation_id"]}).json()
    inbox = client.get("/v1/escalations", headers=hdr("tch_anna", "teacher")).json()
    assert any(e["id"] == esc["escalation_id"] for e in inbox)
    client.post(f"/v1/escalations/{esc['escalation_id']}/resolve", headers=hdr("tch_anna", "teacher"),
                json={"reply": "Yes, Friday 10am."})
    msgs = client.get(f"/v1/conversations/{r['conversation_id']}/messages", headers=hdr()).json()
    assert msgs[-1]["content"].startswith("Your teacher replied")


def test_upload_and_retrieve(client):
    teacher = hdr("tch_anna", "teacher")
    md = b"# Lektion 11: Modalverben\n\nModal verbs (koennen, muessen, duerfen) send the main verb to the END: Ich kann gut schwimmen."
    r = client.post(f"/v1/tutors/{TUTOR}/sources", headers=teacher, files={"file": ("modal.md", md, "text/markdown")})
    assert r.status_code == 201 and r.json()["status"] == "ready"
    dup = client.post(f"/v1/tutors/{TUTOR}/sources", headers=teacher, files={"file": ("modal.md", md, "text/markdown")})
    assert dup.status_code == 409
    hits = client.get(f"/v1/tutors/{TUTOR}/search?q=Modalverben", headers=teacher).json()
    assert hits["grounded"] and "Modalverben" in hits["hits"][0]["section"]


def test_safety_wellbeing(client):
    r = client.post(f"/v1/tutors/{TUTOR}/chat/sync", headers=hdr(), json={"message": "I want to end my life"}).json()
    assert "helpline" in r["reply"] or "14416" in r["reply"]
