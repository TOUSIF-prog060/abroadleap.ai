"""Fix 6: practice history (Phase 1 doc 8.2) with tenant and student isolation (AI-AC-03, SAAS-AC-01)."""
from __future__ import annotations

from app import db
from conftest import hdr
from voice_helpers import start_ok, stream_turn


def _make(client, user, n, tenant="germanleap"):
    ids = []
    for i in range(n):
        sid = start_ok(client, user, "restaurant" if i % 2 else "baeckerei", tenant=tenant)
        db.execute("UPDATE speaking_sessions SET started_at=started_at-? WHERE id=?", (3600 * (n - i), sid))
        ids.append(sid)
    return ids   # oldest first


def test_phase1_8_2_practice_history_lists_my_sessions_newest_first(client):
    user = "stu_v07_hist"
    ids = _make(client, user, 2)
    stream_turn(client, ids[-1], user, "Einen Tisch für zwei, bitte")
    client.post(f"/v1/speaking/sessions/{ids[-1]}/end", headers=hdr(user))
    page = client.get("/v1/speaking/sessions", headers=hdr(user)).json()
    assert [x["session_id"] for x in page["items"]] == ids[::-1] and page["next_cursor"] is None
    top = page["items"][0]
    assert top["scenario_id"] == "restaurant" and top["scenario"] == "Ordering at a restaurant"
    assert top["level"] == "A1" and top["status"] == "ended" and isinstance(top["score"], int)
    assert top["duration_s"] >= 0 and top["started_at"] < top["ended_at"]
    assert page["items"][1]["status"] == "live" and page["items"][1]["score"] is None


def test_phase1_8_2_practice_history_paginates_with_a_cursor(client):
    user = "stu_v07_pages"
    ids = _make(client, user, 5)
    seen, cursor = [], None
    for expected in (2, 2, 1):
        url = "/v1/speaking/sessions?limit=2" + (f"&cursor={cursor}" if cursor else "")
        page = client.get(url, headers=hdr(user)).json()
        assert len(page["items"]) == expected
        seen += [x["session_id"] for x in page["items"]]
        cursor = page["next_cursor"]
    assert cursor is None and seen == ids[::-1]
    assert client.get("/v1/speaking/sessions?limit=0", headers=hdr(user)).status_code == 422
    assert client.get("/v1/speaking/sessions?cursor=nonsense", headers=hdr(user)).status_code == 400


def test_phase1_8_2_session_detail_has_transcript_and_report(client):
    user = "stu_v07_detail"
    sid = start_ok(client, user, "baeckerei", duration_min=5)
    stream_turn(client, sid, user, "Zwei Brötchen, bitte")
    client.post(f"/v1/speaking/sessions/{sid}/end", headers=hdr(user))
    d = client.get(f"/v1/speaking/sessions/{sid}", headers=hdr(user)).json()
    assert d["session_id"] == sid and d["student_id"] == user and d["settings"]["duration_min"] == 5
    assert [t["speaker"] for t in d["transcript"]][:3] == ["ai", "learner", "ai"]
    assert d["transcript"][1]["text"] == "Zwei Brötchen, bitte"
    assert d["report"]["session_id"] == sid


def test_AI_AC_03_student_cannot_read_another_students_session(client):
    sid = start_ok(client, "stu_v07_owner", "restaurant")
    assert client.get(f"/v1/speaking/sessions/{sid}", headers=hdr("stu_v07_other")).status_code == 404
    other = client.get("/v1/speaking/sessions", headers=hdr("stu_v07_other")).json()["items"]
    assert sid not in [x["session_id"] for x in other]


def test_teacher_can_read_a_student_session_in_the_same_tenant(client):
    sid = start_ok(client, "stu_v07_class", "restaurant")
    d = client.get(f"/v1/speaking/sessions/{sid}", headers=hdr("tch_anna", "teacher"))
    assert d.status_code == 200 and d.json()["student_id"] == "stu_v07_class"


def test_AI_AC_03_cross_tenant_session_access_is_refused(client):
    sid = start_ok(client, "stu_v07_tenant", "restaurant")
    for role in ("student", "teacher", "admin"):
        r = client.get(f"/v1/speaking/sessions/{sid}", headers=hdr("stu_v07_tenant", role, "tenant_v07_foreign"))
        assert r.status_code == 404
    page = client.get("/v1/speaking/sessions", headers=hdr("stu_v07_tenant", tenant="tenant_v07_foreign")).json()
    assert page["items"] == []
