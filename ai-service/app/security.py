"""Request identity.

The AI service never manages users or passwords. The main LeapOS backend authenticates the
user and calls this service with trusted headers (server-to-server, protected by SERVICE_KEY):

    X-Service-Key: <shared secret>
    X-Tenant-Id:   germanleap
    X-User-Id:     stu_123
    X-User-Role:   student | teacher | admin

See docs/03-api-contract.md for the full contract."""
from __future__ import annotations

from dataclasses import dataclass

from fastapi import Header, HTTPException

from .config import settings

ROLES = {"student", "teacher", "admin"}


@dataclass(frozen=True)
class Identity:
    tenant_id: str
    user_id: str
    role: str

    @property
    def is_staff(self) -> bool:
        return self.role in {"teacher", "admin"}


def get_identity(
    x_tenant_id: str = Header(..., description="Tenant (organisation) id"),
    x_user_id: str = Header(..., description="User id from the main backend"),
    x_user_role: str = Header("student", description="student | teacher | admin"),
    x_service_key: str | None = Header(None, description="Shared secret (required when SERVICE_KEY is set)"),
) -> Identity:
    if settings.service_key and x_service_key != settings.service_key:
        raise HTTPException(status_code=401, detail="Invalid service key")
    role = x_user_role.lower()
    if role not in ROLES:
        raise HTTPException(status_code=400, detail=f"Unknown role '{x_user_role}'")
    if not x_tenant_id.strip() or not x_user_id.strip():
        raise HTTPException(status_code=400, detail="Tenant and user headers are required")
    return Identity(tenant_id=x_tenant_id.strip(), user_id=x_user_id.strip(), role=role)


def require_staff(identity: Identity) -> None:
    if not identity.is_staff:
        raise HTTPException(status_code=403, detail="Teacher or admin role required")


def require_self_or_staff(identity: Identity, student_id: str) -> None:
    if identity.user_id != student_id and not identity.is_staff:
        raise HTTPException(status_code=403, detail="You can only access your own learner data")
