"""Consent endpoints (voice processing). Always for the caller: tenant and user come from the identity headers."""
from __future__ import annotations

from fastapi import APIRouter, Depends

from .. import consent
from ..security import Identity, get_identity
from .schemas import ConsentGrant

router = APIRouter(prefix="/v1/consents", tags=["Consent"])


@router.get("", summary="My consent records and what is required (current text version, guardian rule)")
def list_consents(identity: Identity = Depends(get_identity)):
    return {"consents": consent.records(identity.tenant_id, identity.user_id), "required": consent.status(identity)}


@router.post("", status_code=201, summary="Give consent (voice_processing). Guardian-only tenants need granted_by=guardian")
def give_consent(body: ConsentGrant, identity: Identity = Depends(get_identity)):
    return consent.grant(identity, body.type, body.version, body.granted_by)


@router.delete("/{consent_type}", summary="Withdraw consent; new voice sessions are refused until it is given again")
def revoke_consent(consent_type: str, identity: Identity = Depends(get_identity)):
    return {"revoked": consent.revoke(identity, consent_type)}
