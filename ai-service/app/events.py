"""Domain events for the platform (client names, docs/client-requirements/SKILL.md section 8).

Transactional-outbox style: an event is a row in `ai_events`; a relay (production: the platform's managed queue)
publishes unpublished rows. Used by chat and voice alike, e.g. `ai.safety.escalated`, `ai.usage.threshold_reached`."""
from __future__ import annotations

import logging
from typing import Any

from . import db

log = logging.getLogger("leaptutor.events")


def emit(tenant_id: str, type_: str, payload: dict[str, Any]) -> str:
    event_id = db.new_id("evt")
    db.execute("INSERT INTO ai_events (id,tenant_id,type,payload,created_at) VALUES (?,?,?,?,?)",
               (event_id, tenant_id, type_, db.dumps(payload), db.now()))
    log.info("event %s tenant=%s %s", type_, tenant_id, payload)
    return event_id


def recent(tenant_id: str, type_: str | None = None, limit: int = 50) -> list[dict[str, Any]]:
    sql, params = "SELECT * FROM ai_events WHERE tenant_id=?", [tenant_id]
    if type_:
        sql += " AND type=?"
        params.append(type_)
    rows = db.query(sql + " ORDER BY created_at DESC LIMIT ?", [*params, min(limit, 200)])
    for r in rows:
        r["payload"] = db.loads(r["payload"], {})
    return rows
