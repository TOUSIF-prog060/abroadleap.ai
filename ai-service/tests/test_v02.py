"""v0.2: real-time memory, conversation history, streaming speech turns, practice tests, caches."""
import json
import threading
import time

from conftest import TUTOR, hdr


def test_seeded_history_is_real(client):
    journey = client.get("/v1/memory/stu_aarav/journey", headers=hdr("stu_aarav")).json()
    kinds = {j["kind"] for j in journey}
    assert {"chat", "speaking", "test"} <= kinds
    assert journey == sorted(journey, key=lambda j: -j["at"])


def test_conversation_list_and_resume(client):
    convs = client.get(f"/v1/conversations?tutor_id={TUTOR}", headers=hdr("stu_aarav")).json()
    assert len(convs) >= 3 and convs[0]["title"]
    msgs = client.get(f"/v1/conversations/{convs[0]['id']}/messages", headers=hdr("stu_aarav")).json()
    assert msgs[0]["role"] == "user"
    # resume: continuing the conversation keeps the same id and grows the count
    r = client.post(f"/v1/tutors/{TUTOR}/chat/sync", headers=hdr("stu_aarav"),
                    json={"message": "Danke!", "conversation_id": convs[0]["id"]}).json()
    assert r["conversation_id"] == convs[0]["id"]


def test_welcome_back_uses_past_sessions(client):
    r = client.post(f"/v1/tutors/{TUTOR}/chat/sync", headers=hdr("stu_rohan"), json={"message": "Hallo!"}).json()
    assert r["reply"].startswith("Welcome back!")
    fresh = client.post(f"/v1/tutors/{TUTOR}/chat/sync", headers=hdr("stu_brand_new"), json={"message": "Hallo!"}).json()
    assert "Welcome back" not in fresh["reply"]


def test_memory_brief_includes_episodes(client):
    from app.memory import store
    brief = store.memory_brief_for_prompt("germanleap", "stu_aarav")
    assert "Past session" in brief and "mastery" in brief


def test_profile_query_count_is_constant(client):
    from app import db
    from app.memory import store
    calls = {"n": 0}
    original = db.query

    def counting(sql, params=()):
        calls["n"] += 1
        return original(sql, params)

    db.query = counting
    try:
        store.profile("germanleap", "stu_aarav")
    finally:
        db.query = original
    assert calls["n"] == 3  # no N+1, whatever the number of skills


def test_realtime_memory_events(client):
    """Writes from any thread (sync endpoints run in a threadpool) reach async subscribers."""
    import asyncio

    from app.memory import events, store

    async def scenario():
        q = events.subscribe("germanleap", "stu_stream")
        try:
            await asyncio.to_thread(
                store.record_error, tenant_id="germanleap", student_id="stu_stream", language="de",
                category="accusative_masculine", original="Ich möchte ein Kaffee.", corrected="Ich möchte einen Kaffee.",
                explanation="", channel="chat", ref_id=None, detector="rules", span="ein Kaffee", fix="einen Kaffee")
            return await asyncio.wait_for(q.get(), timeout=2)
        finally:
            events.unsubscribe("germanleap", "stu_stream", q)

    ev = asyncio.run(scenario())
    assert ev["type"] == "error" and ev["category"] == "accusative_masculine" and ev["fix"] == "einen Kaffee"
    assert events.subscriber_count() == 0


def test_speaking_stream_sends_feedback_then_sentences(client):
    user = "stu_voice"
    sid = client.post("/v1/speaking/sessions", headers=hdr(user), json={"scenario_id": "restaurant"}).json()["session_id"]
    with client.stream("POST", f"/v1/speaking/sessions/{sid}/turns/stream", headers=hdr(user),
                       json={"text": "Ich möchte ein Wasser, bitte.", "confidence": 0.9}) as r:
        events = [line[7:] for line in r.iter_lines() if line.startswith("event:")]
    assert events[0] == "feedback" and "sentence" in events and events[-1] == "done"


def test_practice_test_updates_memory(client):
    user = "stu_tester"
    start = client.post("/v1/assessments/start", headers=hdr(user), json={"kind": "lesson", "lesson": "L5"}).json()
    from app.assessment.bank import BY_ID
    answers = {}
    for i, q in enumerate(start["questions"]):
        bq = BY_ID[q["id"]]
        answers[q["id"]] = bq.accept[0] if i % 2 else next(o for o in bq.options if o not in bq.accept) if bq.options else "x"
    res = client.post(f"/v1/assessments/attempts/{start['attempt_id']}/submit", headers=hdr(user),
                      json={"answers": answers}).json()
    assert 0 < res["score"] < res["max_score"]
    cat = res["categories"][0]
    assert "mastery_before" in cat and "mastery_after" in cat
    prof = client.get(f"/v1/memory/{user}/profile", headers=hdr(user)).json()
    assert "test" in prof["skills"][0]["seen_in"]
    adaptive = client.post("/v1/assessments/start", headers=hdr(user), json={"kind": "adaptive"}).json()
    assert adaptive["questions"][0]["category"] == "perfekt_sein"  # targets the weakest pattern


def test_index_cache_invalidates_on_upload(client):
    teacher = hdr("tch_anna", "teacher")
    before = client.get(f"/v1/tutors/{TUTOR}/search?q=Zebrastreifen", headers=teacher).json()
    assert not before["grounded"]
    md = b"# Lektion 99: Verkehr\n\nDer Zebrastreifen ist ein Fussgaengerueberweg. Am Zebrastreifen haben Fussgaenger Vorrang."
    assert client.post(f"/v1/tutors/{TUTOR}/sources", headers=teacher,
                       files={"file": ("verkehr.md", md, "text/markdown")}).status_code == 201
    after = client.get(f"/v1/tutors/{TUTOR}/search?q=Zebrastreifen", headers=teacher).json()
    assert after["grounded"] and "Verkehr" in after["hits"][0]["section"]


def test_openai_payload_for_fast_and_reasoning_models():
    from app.providers.llm import LLMRequest, build_chat_payload
    req = LLMRequest(messages=[{"role": "user", "content": "Hallo"}], task="tutor_reply", temperature=0.4, max_tokens=450)
    fast = build_chat_payload("gpt-4.1-mini", req)
    assert fast["temperature"] == 0.4 and fast["max_completion_tokens"] == 450 and "reasoning_effort" not in fast
    reasoning = build_chat_payload("gpt-5-mini", req)
    assert "temperature" not in reasoning and reasoning["reasoning_effort"] and reasoning["max_completion_tokens"] > 450


def test_health_explains_offline_mode(client):
    h = client.get("/v1/health").json()
    assert h["llm"]["provider"] == "offline" and "note" in h
