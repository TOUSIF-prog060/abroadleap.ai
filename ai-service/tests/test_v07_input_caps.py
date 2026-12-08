"""Fix 3: input length caps on the speaking endpoints (oversize input is refused with 422, before any work)."""
from __future__ import annotations

import pytest

from conftest import hdr
from voice_helpers import start_ok

LONG = "Brötchen " * 40          # 360 characters
HUGE = "x" * 1001


@pytest.mark.parametrize("body", [
    {"target": LONG, "heard": "Brötchen"},
    {"target": "Brötchen", "heard": LONG},
    {"target": "Brötchen", "heard": "Brötchen", "alternatives": ["ok", HUGE]},
])
def test_oversize_pronunciation_check_input_is_rejected_422(client, body):
    r = client.post("/v1/speaking/pronunciation-check", headers=hdr("stu_v07_caps"), json=body)
    assert r.status_code == 422


def test_pronunciation_check_at_the_limits_is_accepted(client):
    r = client.post("/v1/speaking/pronunciation-check", headers=hdr("stu_v07_caps"),
                    json={"target": "a" * 300, "heard": "a" * 300, "alternatives": ["b" * 1000]})
    assert r.status_code == 200


def test_oversize_recognition_alternative_in_a_voice_turn_is_rejected_422(client):
    sid = start_ok(client, "stu_v07_caps2", "restaurant")
    for path in ("turns", "turns/stream"):
        r = client.post(f"/v1/speaking/sessions/{sid}/{path}", headers=hdr("stu_v07_caps2"),
                        json={"text": "Ein Wasser", "alternatives": [HUGE]})
        assert r.status_code == 422
