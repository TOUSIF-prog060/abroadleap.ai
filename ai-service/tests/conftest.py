import os
import tempfile

import pytest

# Configure before the app is imported: isolated DB, deterministic offline providers.
_tmp = tempfile.mkdtemp()
os.environ["DB_PATH"] = os.path.join(_tmp, "test.db")
os.environ["LLM_PROVIDER"] = "offline"
os.environ["EMBED_PROVIDER"] = "offline"
os.environ["SEED_DEMO_DATA"] = "true"
# v0.7 counts voice turns in the shared daily limit; the teacher corpus runs ~2,000 turns as one student.
# The limit tests (test_v07_usage_limits.py) set their own small limits.
os.environ["STUDENT_DAILY_MESSAGE_LIMIT"] = "100000"

from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402

TENANT = "germanleap"
TUTOR = "tut_demo_german"


def hdr(user="stu_priya", role="student", tenant=TENANT):
    return {"X-Tenant-Id": tenant, "X-User-Id": user, "X-User-Role": role}


@pytest.fixture(scope="session")
def client():
    with TestClient(app) as c:
        yield c


# Test files written before v0.7 start voice sessions without the (new) consent step. They keep testing what
# they were written for; consent itself is tested in test_v07_consent.py and every v0.7 file gives consent first.
_PRE_V07 = {"test_api", "test_pronounce", "test_roleplay", "test_teacher", "test_v02", "test_teacher_corpus",
            "test_client_acceptance", "test_rules"}


@pytest.fixture(autouse=True)
def _voice_consent_for_pre_v07_tests(request, monkeypatch):
    if request.module.__name__ in _PRE_V07:
        from app import consent
        monkeypatch.setattr(consent, "require_voice", lambda identity: None)
