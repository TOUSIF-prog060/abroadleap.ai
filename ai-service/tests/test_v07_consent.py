"""Fix 4: voice consent (client: Voice Tutor "Consent"; AI-FR-10; minors need parental consent; AI-AC-03)."""
from __future__ import annotations

from conftest import hdr
from voice_helpers import VOICE_VERSION, give_consent, start

ACADLEAP = "acadleap"   # seeded with voice_requires_guardian_consent = on


def _status(client, user, tenant="germanleap"):
    return client.get("/v1/consents", headers=hdr(user, tenant=tenant)).json()


def test_AI_FR_10_voice_session_without_consent_is_refused_403(client):
    user = "stu_v07_noconsent"
    r = start(client, user, "restaurant", consent=False)
    assert r.status_code == 403
    d = r.json()["detail"]
    assert d["code"] == "consent_required" and d["type"] == "voice_processing" and d["version"] == VOICE_VERSION
    st = _status(client, user)
    assert st["consents"] == [] and st["required"]["voice_processing"]["active"] is False
    assert give_consent(client, user).status_code == 201
    assert start(client, user, "restaurant", consent=False).status_code == 201


def test_AI_FR_10_revoked_voice_consent_is_refused_403(client):
    user = "stu_v07_revoke"
    give_consent(client, user)
    assert start(client, user, "baeckerei", consent=False).status_code == 201
    r = client.delete("/v1/consents/voice_processing", headers=hdr(user))
    assert r.status_code == 200 and r.json() == {"revoked": 1}
    assert start(client, user, "baeckerei", consent=False).status_code == 403
    rec = _status(client, user)["consents"][0]
    assert rec["revoked_at"] is not None and rec["version"] == VOICE_VERSION and rec["granted_by"] == "self"


def test_AI_FR_10_guardian_only_tenant_rejects_self_consent(client):
    user = "stu_v07_minor"
    assert _status(client, user, ACADLEAP)["required"]["voice_processing"]["guardian_required"] is True
    r = give_consent(client, user, tenant=ACADLEAP, granted_by="self")
    assert r.status_code == 403 and r.json()["detail"]["code"] == "guardian_consent_required"
    r = start(client, user, "restaurant", tenant=ACADLEAP, consent=False)
    assert r.status_code == 403 and r.json()["detail"]["guardian_required"] is True
    assert give_consent(client, user, tenant=ACADLEAP, granted_by="guardian").status_code == 201
    assert start(client, user, "restaurant", tenant=ACADLEAP, consent=False).status_code == 201


def test_AI_AC_03_voice_consent_is_tenant_scoped(client):
    user = "stu_v07_twotenants"
    give_consent(client, user, tenant="germanleap")
    assert start(client, user, "restaurant", tenant="germanleap", consent=False).status_code == 201
    # the same user id in another tenant has not consented there
    assert start(client, user, "restaurant", tenant="tenant_v07_other", consent=False).status_code == 403
    assert _status(client, user, "tenant_v07_other")["consents"] == []
    # revoking in the other tenant does not touch the first tenant's record
    assert client.delete("/v1/consents/voice_processing", headers=hdr(user, tenant="tenant_v07_other")).json() == \
        {"revoked": 0}
    assert start(client, user, "restaurant", tenant="germanleap", consent=False).status_code == 201


def test_consent_input_is_validated(client):
    h = hdr("stu_v07_badconsent")
    assert client.post("/v1/consents", headers=h, json={"version": VOICE_VERSION, "granted_by": "teacher"}).status_code == 422
    assert client.post("/v1/consents", headers=h, json={"type": "marketing", "version": "x"}).status_code == 422
    assert client.post("/v1/consents", headers=h, json={"version": ""}).status_code == 422
    assert client.delete("/v1/consents/marketing", headers=h).status_code == 404
