import uuid
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from softwaretestpilot_api.infrastructure.models.entities import AuditEvent


async def record_audit(
    session: AsyncSession,
    *,
    event_type: str,
    resource_type: str,
    actor_user_id: uuid.UUID | None,
    workspace_id: uuid.UUID | None = None,
    resource_id: str | None = None,
    metadata: dict[str, Any] | None = None,
) -> None:
    session.add(
        AuditEvent(
            workspace_id=workspace_id,
            actor_user_id=actor_user_id,
            event_type=event_type,
            resource_type=resource_type,
            resource_id=resource_id,
            metadata_json=metadata or {},
        )
    )
