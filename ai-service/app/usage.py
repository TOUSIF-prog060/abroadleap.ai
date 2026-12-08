"""Usage limits and metering shared by the text tutor and the Speaking Room (AI-FR-06, AI-AC-05).

Limits (config.py):
* daily_turns          per student, rolling 24 h: chat messages + voice turns together (staff exempt)
* voice_minutes_day    per student, rolling 24 h (staff exempt)
* voice_minutes_month  per tenant, calendar month in Asia/Kolkata (everyone counts)

Soft limit (USAGE_SOFT_LIMIT_PCT) warns; hard limit (100 %) blocks new usage only. Reaching either records one
admin notification per scope, metric, level and period and emits `ai.usage.threshold_reached` once.
Voice minutes come from the server clock, never from client timing (see meter_voice)."""
from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Any

from . import db, events
from .config import settings
from .security import Identity

log = logging.getLogger("leaptutor.usage")
IST = timezone(timedelta(hours=5, minutes=30))
# A gap between two voice turns longer than this is billed as this much (a session left open is not talking time).
MAX_BILLED_GAP_S = 300.0

MESSAGES = {
    "daily_turns": "You've reached today's AI practice limit. It resets within 24 hours.",
    "voice_minutes_day": "You've used today's speaking minutes. You can practise again tomorrow.",
    "voice_minutes_month": "Your institute's speaking minutes for this month are used up. Your admin has been told.",
}
WARNINGS = {
    "daily_turns": "You've used most of today's AI practice.",
    "voice_minutes_day": "You've used most of today's speaking minutes.",
    "voice_minutes_month": "Your institute has used most of this month's speaking minutes.",
}


@dataclass
class Check:
    metric: str
    scope: str            # user | tenant
    used: float
    limit: float
    level: str | None     # None | soft | hard

    def public(self) -> dict[str, Any]:
        return {"metric": self.metric, "scope": self.scope, "used": round(self.used, 1), "limit": self.limit,
                "level": self.level, "message": (MESSAGES if self.level == "hard" else WARNINGS)[self.metric]}


class LimitReached(Exception):
    def __init__(self, check: Check):
        super().__init__(MESSAGES[check.metric])
        self.check = check
        self.message = MESSAGES[check.metric]


# ---------------------------------------------------------------------------------------------- counters
def daily_turns(tenant_id: str, user_id: str) -> int:
    since = db.now() - 86400
    chat = db.query_one(
        "SELECT COUNT(*) AS n FROM messages m JOIN conversations c ON c.id=m.conversation_id "
        "WHERE c.tenant_id=? AND c.student_id=? AND m.role='user' AND m.created_at>?",
        (tenant_id, user_id, since))["n"]
    # every metered voice turn writes one usage row (meter_voice): cheap to count on the (tenant, user, time) index
    voice = db.query_one(
        "SELECT COUNT(*) AS n FROM usage_events WHERE tenant_id=? AND user_id=? AND created_at>? "
        "AND voice_seconds IS NOT NULL", (tenant_id, user_id, since))["n"]
    return chat + voice


def user_voice_minutes(tenant_id: str, user_id: str) -> float:
    row = db.query_one("SELECT COALESCE(SUM(voice_seconds),0) AS s FROM usage_events "
                       "WHERE tenant_id=? AND user_id=? AND created_at>?", (tenant_id, user_id, db.now() - 86400))
    return row["s"] / 60


def _month_start() -> float:
    return datetime.now(IST).replace(day=1, hour=0, minute=0, second=0, microsecond=0).timestamp()


def tenant_voice_minutes(tenant_id: str) -> float:
    row = db.query_one("SELECT COALESCE(SUM(voice_seconds),0) AS s FROM usage_events WHERE tenant_id=? AND created_at>=?",
                       (tenant_id, _month_start()))
    return row["s"] / 60


def _period(metric: str) -> str:
    return datetime.now(IST).strftime("%Y-%m" if metric == "voice_minutes_month" else "%Y-%m-%d")


def _level(used: float, limit: float) -> str | None:
    if limit <= 0:
        return None
    if used >= limit:
        return "hard"
    if used >= limit * settings.usage_soft_limit_pct / 100:
        return "soft"
    return None


def checks(identity: Identity, voice: bool, metered_turn: bool = False) -> list[Check]:
    """`metered_turn`: the turn being checked was already metered (its usage row exists), so it is not counted
    against itself; its voice time is, so the turn that crosses the minutes limit is refused."""
    out: list[Check] = []
    if not identity.is_staff:
        n = daily_turns(identity.tenant_id, identity.user_id) - (1 if metered_turn else 0)
        out.append(Check("daily_turns", "user", n, settings.student_daily_message_limit,
                         _level(n, settings.student_daily_message_limit)))
        if voice:
            m = user_voice_minutes(identity.tenant_id, identity.user_id)
            out.append(Check("voice_minutes_day", "user", m, settings.student_daily_voice_minutes,
                             _level(m, settings.student_daily_voice_minutes)))
    if voice:
        m = tenant_voice_minutes(identity.tenant_id)
        out.append(Check("voice_minutes_month", "tenant", m, settings.tenant_monthly_voice_minutes,
                         _level(m, settings.tenant_monthly_voice_minutes)))
    return out


# ---------------------------------------------------------------------------------------------- enforcement
def _notify(identity: Identity, c: Check) -> None:
    """One admin notification + one event per scope, metric, level and period (not per turn)."""
    user = identity.user_id if c.scope == "user" else ""
    period = _period(c.metric)
    exists = db.query_one("SELECT 1 AS x FROM admin_notifications WHERE tenant_id=? AND user_id=? AND metric=? "
                          "AND level=? AND period=?", (identity.tenant_id, user, c.metric, c.level, period))
    if exists:
        return
    db.execute(
        "INSERT OR IGNORE INTO admin_notifications (id,tenant_id,user_id,kind,metric,level,period,used,limit_value,"
        "message,created_at) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
        (db.new_id("ntf"), identity.tenant_id, user, "usage.threshold_reached", c.metric, c.level, period,
         round(c.used, 2), c.limit, c.public()["message"], db.now()))
    events.emit(identity.tenant_id, "ai.usage.threshold_reached", {
        "scope": c.scope, "user_id": user or None, "metric": c.metric, "level": c.level,
        "used": round(c.used, 2), "limit": c.limit, "period": period})


def enforce(identity: Identity, voice: bool = False, metered_turn: bool = False) -> dict[str, Any] | None:
    """Call before new usage. Raises LimitReached at a hard limit; returns a warning at a soft limit."""
    found = [c for c in checks(identity, voice, metered_turn) if c.level]
    for c in found:
        _notify(identity, c)
    hard = next((c for c in found if c.level == "hard"), None)
    if hard:
        raise LimitReached(hard)
    soft = next((c for c in found if c.level == "soft"), None)
    return soft.public() if soft else None


# ---------------------------------------------------------------------------------------------- voice metering
def meter_voice(identity: Identity, session: dict[str, Any], feature: str, speech_ms: int | None = None) -> float:
    """Bill the time since the last metered point of this session (session start, then each turn) on the server
    clock. Gaps longer than MAX_BILLED_GAP_S count as MAX_BILLED_GAP_S. The client's speech_ms is only summed as a
    cross-check; it never changes what is billed."""
    now = db.now()
    since = session.get("metered_at") or session["started_at"]
    seconds = max(0.0, min(now - since, MAX_BILLED_GAP_S))
    speech_total = int(session.get("speech_ms_total") or 0) + int(speech_ms or 0)
    billed = float(session.get("voice_seconds") or 0) + seconds
    with db.tx() as conn:  # one commit for both rows
        conn.execute("UPDATE speaking_sessions SET metered_at=?, voice_seconds=?, speech_ms_total=? WHERE id=?",
                     (now, billed, speech_total, session["id"]))
        conn.execute(
            "INSERT INTO usage_events (tenant_id,user_id,feature,provider,model,latency_ms,status,voice_seconds,"
            "created_at) VALUES (?,?,?,?,?,?,?,?,?)",
            (identity.tenant_id, identity.user_id, feature, "voice", "server-clock", 0, "ok", seconds, now))
    session.update(metered_at=now, voice_seconds=billed, speech_ms_total=speech_total)
    if speech_total / 1000 > billed + 30:
        log.warning("session %s: client speech time %.0fs exceeds server clock %.0fs (not billed)",
                    session["id"], speech_total / 1000, billed)
    return seconds


def notifications(tenant_id: str, limit: int = 50) -> list[dict[str, Any]]:
    return db.query("SELECT * FROM admin_notifications WHERE tenant_id=? ORDER BY created_at DESC LIMIT ?",
                    (tenant_id, min(limit, 200)))
