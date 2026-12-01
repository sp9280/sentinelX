import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import utc_now
from app.core.redis_client import publish_org_event
from app.modules.notifications.models import Notification, NotificationDelivery


class NotificationService:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def create_org_notification(
        self,
        *,
        organization_id: uuid.UUID,
        title: str,
        message: str,
        severity: str = "medium",
        category: str = "incident",
        resource_type: str | None = None,
        resource_id: str | None = None,
        dedup_key: str | None = None,
    ) -> Notification | None:
        if dedup_key:
            existing = (
                await self.db.execute(
                    select(Notification).where(
                        Notification.organization_id == organization_id,
                        Notification.dedup_key == dedup_key,
                    )
                )
            ).scalar_one_or_none()
            if existing is not None:
                return existing

        notif = Notification(
            organization_id=organization_id,
            user_id=None,
            title=title,
            message=message,
            severity=severity,
            category=category,
            resource_type=resource_type,
            resource_id=resource_id,
            dedup_key=dedup_key,
        )
        self.db.add(notif)
        await self.db.flush()

        self.db.add(
            NotificationDelivery(
                notification_id=notif.id,
                channel="in_app",
                status="DELIVERED",
                attempts=1,
            )
        )

        await publish_org_event(
            str(organization_id),
            "notifications",
            {
                "id": str(uuid.uuid4()),
                "type": "notification.created",
                "version": 1,
                "occurred_at": utc_now().isoformat(),
                "data": {
                    "notification_id": str(notif.id),
                    "title": notif.title,
                    "severity": notif.severity,
                    "resource_type": notif.resource_type,
                    "resource_id": notif.resource_id,
                },
            },
        )
        return notif
