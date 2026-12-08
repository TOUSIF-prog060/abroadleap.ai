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
