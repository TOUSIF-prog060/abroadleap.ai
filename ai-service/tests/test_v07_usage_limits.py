"""Fix 2: usage limits and voice-minute metering (AI-FR-06, AI-AC-05, AI-AC-03)."""
from __future__ import annotations

import dataclasses

import pytest

from app import db, usage
from conftest import TENANT, TUTOR, hdr
from voice_helpers import first, start, start_ok, stream_turn


@pytest.fixture
def limits(monkeypatch):
    def set_(**kw):
        monkeypatch.setattr(usage, "settings", dataclasses.replace(usage.settings, **kw))
    return set_


def _notes(tenant, user="", metric=None):
    sql, p = "SELECT * FROM admin_notifications WHERE tenant_id=? AND user_id=?", [tenant, user]
    if metric:
        sql += " AND metric=?"
        p.append(metric)
    return db.query(sql, p)


def _events(tenant, level=None):
    rows = [dict(r, payload=db.loads(r["payload"])) for r in
            db.query("SELECT * FROM ai_events WHERE tenant_id=? AND type='ai.usage.threshold_reached'", (tenant,))]
    return [r for r in rows if level is None or r["payload"]["level"] == level]


def _back_date(sid, seconds):
    db.execute("UPDATE speaking_sessions SET metered_at=? WHERE id=?", (db.now() - seconds, sid))


def test_AI_AC_05_voice_limit_stops_and_notifies_admin(client, limits):
    limits(student_daily_message_limit=5, usage_soft_limit_pct=80)
    tenant, user = "tenant_v07_ac05", "stu_ac05"
    sid = start_ok(client, user, "restaurant", tenant=tenant)
    warnings = []
    for i in range(5):                                         # turns 1-5 allowed; the 5th is past the soft limit
        code, events = stream_turn(client, sid, user, f"Ich möchte einen Kaffee {i}", tenant=tenant)
        assert code == 200
        warnings.append(first(events, "feedback")["usage_warning"])
    assert warnings[:4] == [None] * 4 and warnings[4]["level"] == "soft" and warnings[4]["metric"] == "daily_turns"
    code, err = stream_turn(client, sid, user, "Die Rechnung, bitte", tenant=tenant)    # hard limit: stop gracefully
    assert code == 429
    detail = err["detail"]
    assert detail["code"] == "usage_limit" and detail["metric"] == "daily_turns" and "resets" in detail["message"]
    assert detail["report"]["session_id"] == sid and "score" in detail["report"]           # ended with its report
    assert db.query_one("SELECT status FROM speaking_sessions WHERE id=?", (sid,))["status"] == "ended"
    assert start(client, user, "baeckerei", tenant=tenant).status_code == 429             # and no new sessions
    # the admin is notified: soft and hard, visible in the admin API, with an event for each
    levels = sorted(n["level"] for n in _notes(tenant, user, "daily_turns"))
    assert levels == ["hard", "soft"]
    admin = client.get("/v1/admin/notifications", headers=hdr("adm_1", "admin", tenant=tenant)).json()
    assert {(n["user_id"], n["level"]) for n in admin} >= {(user, "soft"), (user, "hard")}
    assert {e["payload"]["level"] for e in _events(tenant)} == {"soft", "hard"}


def test_AI_FR_06_chat_and_voice_share_one_daily_counter(client, limits):
    limits(student_daily_message_limit=4)
    user = "stu_v07_shared"
    for i in range(2):
        r = client.post(f"/v1/tutors/{TUTOR}/chat/sync", headers=hdr(user), json={"message": f"Was ist Perfekt {i}?"})
        assert r.status_code == 200
    sid = start_ok(client, user, "restaurant")
    for i in range(2):
        assert stream_turn(client, sid, user, f"Ein Wasser {i}")[0] == 200
    assert usage.daily_turns(TENANT, user) == 4
    r = client.post(f"/v1/tutors/{TUTOR}/chat/sync", headers=hdr(user), json={"message": "Und jetzt?"})
    assert r.status_code == 429                                              # chat blocked by voice usage
    assert stream_turn(client, sid, user, "Noch ein Wasser")[0] == 429       # voice blocked by the same counter


def test_AI_FR_06_voice_minutes_hard_stop_on_server_clock(client, limits):
    limits(student_daily_voice_minutes=1)
    user = "stu_v07_minutes"
    sid = start_ok(client, user, "baeckerei")
    _back_date(sid, 40)
    code, events = stream_turn(client, sid, user, "Guten Morgen")             # 40 s billed: under 1 minute
    assert code == 200 and first(events, "feedback")["usage_warning"] is None
    _back_date(sid, 30)
    code, err = stream_turn(client, sid, user, "Zwei Brötchen, bitte")        # 70 s billed: over 1 minute
    assert code == 429 and err["detail"]["metric"] == "voice_minutes_day" and err["detail"]["report"]
    s = db.query_one("SELECT status, voice_seconds FROM speaking_sessions WHERE id=?", (sid,))
    assert s["status"] == "ended" and 69 <= s["voice_seconds"] <= 75
    rows = db.query("SELECT feature, voice_seconds FROM usage_events WHERE user_id=? AND voice_seconds IS NOT NULL",
                    (user,))
    assert {r["feature"] for r in rows} == {"speaking.turn"} and 69 <= sum(r["voice_seconds"] for r in rows) <= 75
    # the admin usage endpoint shows the minutes per tenant / user / feature
    by_user = client.get("/v1/admin/usage?by_user=true", headers=hdr("tch_anna", "teacher")).json()
    mine = [r for r in by_user if r["user_id"] == user and r["provider"] == "voice"]
    assert mine and mine[0]["feature"] == "speaking.turn" and mine[0]["voice_minutes"] >= 1.15
    assert start(client, user, "baeckerei").status_code == 429


def test_AI_FR_06_voice_minutes_ignore_client_timing(client):
    user = "stu_v07_clock"
    sid = start_ok(client, user, "baeckerei")
    r = client.post(f"/v1/speaking/sessions/{sid}/turns", headers=hdr(user),
                    json={"text": "Guten Morgen", "speech_ms": 120000, "wait_ms": 120000})
    assert r.status_code == 200
    s = db.query_one("SELECT voice_seconds, speech_ms_total FROM speaking_sessions WHERE id=?", (sid,))
    assert s["voice_seconds"] < 5 and s["speech_ms_total"] == 120000          # billed: server clock only


def test_AI_FR_06_idle_gap_is_capped(client):
    user = "stu_v07_idle"
    sid = start_ok(client, user, "baeckerei")
    _back_date(sid, 3 * 3600)                                                  # left open for three hours
    assert stream_turn(client, sid, user, "Hallo")[0] == 200
    s = db.query_one("SELECT voice_seconds FROM speaking_sessions WHERE id=?", (sid,))
    assert s["voice_seconds"] == pytest.approx(usage.MAX_BILLED_GAP_S, abs=2)


def test_AI_AC_05_one_notification_per_period_not_per_turn(client, limits):
    limits(student_daily_message_limit=2, usage_soft_limit_pct=50)
    tenant, user = "tenant_v07_once", "stu_once"
    sid = start_ok(client, user, "restaurant", tenant=tenant)
    for _ in range(2):
        stream_turn(client, sid, user, "Ein Wasser", tenant=tenant)           # 2nd turn: soft
    for _ in range(4):                                                         # repeated hard-limit hits
        assert start(client, user, "restaurant", tenant=tenant).status_code == 429
    notes = _notes(tenant, user, "daily_turns")
    assert sorted(n["level"] for n in notes) == ["hard", "soft"]
    assert len(_events(tenant, "hard")) == 1 and len(_events(tenant, "soft")) == 1


def test_AI_AC_05_tenant_monthly_voice_budget_blocks_and_notifies(client, limits):
    limits(tenant_monthly_voice_minutes=1)
    tenant = "tenant_v07_budget"
    sid = start_ok(client, "stu_b1", "baeckerei", tenant=tenant)
    _back_date(sid, 65)
    code, err = stream_turn(client, sid, "stu_b1", "Hallo", tenant=tenant)
    assert code == 429 and err["detail"]["metric"] == "voice_minutes_month"
    assert start(client, "stu_b2", "baeckerei", tenant=tenant).status_code == 429   # every user of the tenant
    tn = _notes(tenant, "", "voice_minutes_month")
    assert [n["level"] for n in tn] == ["hard"]                                      # tenant-wide notice
    assert _events(tenant, "hard")[0]["payload"]["scope"] == "tenant"


def test_AI_AC_03_usage_counters_and_notifications_are_tenant_isolated(client, limits):
    limits(student_daily_message_limit=2)
    user = "stu_same_id"
    sid = start_ok(client, user, "restaurant", tenant="tenant_v07_iso_a")
    for _ in range(2):
        stream_turn(client, sid, user, "Ein Wasser", tenant="tenant_v07_iso_a")
    assert start(client, user, "restaurant", tenant="tenant_v07_iso_a").status_code == 429
    # same user id in another tenant: its own counter, no limit hit, no notices from tenant A
    assert usage.daily_turns("tenant_v07_iso_b", user) == 0
    assert start(client, user, "restaurant", tenant="tenant_v07_iso_b").status_code == 201
    b_admin = client.get("/v1/admin/notifications", headers=hdr("adm_b", "admin", tenant="tenant_v07_iso_b")).json()
    assert b_admin == []
    assert not client.get("/v1/admin/usage?by_user=true",
                          headers=hdr("adm_b", "admin", tenant="tenant_v07_iso_b")).json()


def test_staff_are_exempt_from_student_limits(client, limits):
    limits(student_daily_message_limit=1)
    sid = start_ok(client, "tch_v07", "restaurant", tenant="tenant_v07_staff", role="teacher")
    for _ in range(3):
        code, _ = stream_turn(client, sid, "tch_v07", "Ein Wasser", tenant="tenant_v07_staff", role="teacher")
        assert code == 200
