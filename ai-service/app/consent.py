"""Consent records (client: Voice Tutor "Consent"; AI-FR-10; under-18 learners need a guardian's consent).

A voice session can only start with an active `voice_processing` consent for this tenant and user. Tenants with
`voice_requires_guardian_consent` (e.g. AcadLeap, under-18 learners) accept only consent given by a guardian.
The learner's age is not known here: it will come from the LMS (see the open questions in docs/07)."""
from __future__ import annotations

from typing import Any

from fastapi import HTTPException

from . import db
from .security import Identity

VOICE = "voice_processing"
TYPES = {VOICE}
# Bump when the consent text changes (the demo shows the text; the platform UI must show the same version).
CURRENT_VERSION = {VOICE: "voice-2026-12"}


def guardian_required(tenant_id: str) -> bool:
    row = db.query_one("SELECT voice_requires_guardian_consent AS g FROM tenant_settings WHERE tenant_id=?",
                       (tenant_id,))
    return bool(row and row["g"])


def records(tenant_id: str, user_id: str) -> list[dict[str, Any]]:
    return db.query("SELECT id, type, version, granted_by, granted_at, revoked_at FROM consent_records "
                    "WHERE tenant_id=? AND user_id=? ORDER BY granted_at DESC", (tenant_id, user_id))


def active(tenant_id: str, user_id: str, type_: str = VOICE) -> dict[str, Any] | None:
    sql = ("SELECT * FROM consent_records WHERE tenant_id=? AND user_id=? AND type=? AND revoked_at IS NULL")
    if type_ == VOICE and guardian_required(tenant_id):
        sql += " AND granted_by='guardian'"
    return db.query_one(sql + " ORDER BY granted_at DESC LIMIT 1", (tenant_id, user_id, type_))


def status(identity: Identity) -> dict[str, Any]:
    return {VOICE: {"active": active(identity.tenant_id, identity.user_id) is not None,
                    "version": CURRENT_VERSION[VOICE],
                    "guardian_required": guardian_required(identity.tenant_id)}}


def grant(identity: Identity, type_: str, version: str, granted_by: str) -> dict[str, Any]:
    if type_ not in TYPES:
        raise HTTPException(404, "Unknown consent type")
    if type_ == VOICE and granted_by != "guardian" and guardian_required(identity.tenant_id):
        raise HTTPException(403, {"code": "guardian_consent_required",
                                  "message": "A parent or guardian must give this consent."})
    cid = db.new_id("cns")
    db.execute("INSERT INTO consent_records (id,tenant_id,user_id,type,version,granted_by,granted_at) "
               "VALUES (?,?,?,?,?,?,?)", (cid, identity.tenant_id, identity.user_id, type_, version, granted_by, db.now()))
    return db.query_one("SELECT id, type, version, granted_by, granted_at, revoked_at FROM consent_records WHERE id=?",
                        (cid,))


def revoke(identity: Identity, type_: str) -> int:
    if type_ not in TYPES:
        raise HTTPException(404, "Unknown consent type")
    n = db.query_one("SELECT COUNT(*) AS n FROM consent_records WHERE tenant_id=? AND user_id=? AND type=? "
                     "AND revoked_at IS NULL", (identity.tenant_id, identity.user_id, type_))["n"]
    db.execute("UPDATE consent_records SET revoked_at=? WHERE tenant_id=? AND user_id=? AND type=? "
               "AND revoked_at IS NULL", (db.now(), identity.tenant_id, identity.user_id, type_))
    return n


def require_voice(identity: Identity) -> None:
    if not active(identity.tenant_id, identity.user_id):
        raise HTTPException(403, {
            "code": "consent_required", "type": VOICE, "version": CURRENT_VERSION[VOICE],
            "guardian_required": guardian_required(identity.tenant_id),
            "message": "Please agree to voice processing before your first speaking session."})
