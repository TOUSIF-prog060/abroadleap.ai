"""Helpers for the v0.7 Speaking Room tests (voice safety, limits, consent, settings, history)."""
from __future__ import annotations

import json

from conftest import TENANT, hdr


def start(client, user, scenario="restaurant", tenant=TENANT, role="student", **body):
    """Start a voice session the way a client does (status code + JSON)."""
    r = client.post("/v1/speaking/sessions", headers=hdr(user, role, tenant), json={"scenario_id": scenario, **body})
    return r


def start_ok(client, user, scenario="restaurant", tenant=TENANT, role="student", **body) -> str:
    r = start(client, user, scenario, tenant, role, **body)
    assert r.status_code == 201, r.text
    return r.json()["session_id"]


def stream_turn(client, sid, user, text, alternatives=None, tenant=TENANT, role="student"):
    """POST a streamed turn. Returns (status_code, [(event, data), ...]) or (status_code, error_json)."""
    with client.stream("POST", f"/v1/speaking/sessions/{sid}/turns/stream", headers=hdr(user, role, tenant),
                       json={"text": text, "confidence": 0.9, "alternatives": alternatives or []}) as r:
        if r.status_code != 200:
            r.read()
            return r.status_code, r.json()
        events, name = [], None
        for line in r.iter_lines():
            if line.startswith("event:"):
                name = line[7:].strip()
            elif line.startswith("data:"):
                events.append((name, json.loads(line[6:])))
        return 200, events


def first(events, name):
    return next((d for n, d in events if n == name), None)
