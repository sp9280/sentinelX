import uuid
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import redact_dict
from app.modules.audit.models import AuditLog


async def write_audit_log(
    db: AsyncSession,
    *,
    organization_id: uuid.UUID | None,
    actor_user_id: uuid.UUID | None,
    actor_email: str | None,
    action: str,
    resource_type: str,
    resource_id: str | None = None,
    request_id: str | None = None,
    ip_address: str | None = None,
    metadata: dict[str, Any] | None = None,
) -> AuditLog:
    entry = AuditLog(
        organization_id=organization_id,
        actor_user_id=actor_user_id,
        actor_email=actor_email,
        action=action,
        resource_type=resource_type,
        resource_id=str(resource_id) if resource_id else None,
        request_id=request_id,
        ip_address=ip_address,
        metadata_json=redact_dict(metadata or {}),
    )
    db.add(entry)
    return entry
