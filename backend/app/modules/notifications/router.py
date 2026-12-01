import uuid

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import utc_now
from app.core.dependencies import AuthContext, get_auth_context
from app.core.exceptions import NotFoundError
from app.core.session import get_db
from app.modules.notifications.models import Notification, NotificationPreference

router = APIRouter(prefix="/notifications", tags=["Notifications"])


class PreferenceUpdate(BaseModel):
    in_app_enabled: bool = True
    email_enabled: bool = False
    browser_enabled: bool = False
    min_severity: str = Field(default="low", pattern="^(informational|low|medium|high|critical)$")


@router.get("")
async def list_notifications(
    ctx: AuthContext = Depends(get_auth_context),
    db: AsyncSession = Depends(get_db),
) -> dict:
    stmt = (
        select(Notification)
        .where(
            Notification.organization_id == ctx.organization.id,
            (Notification.user_id.is_(None)) | (Notification.user_id == ctx.user.id),
        )
        .order_by(Notification.created_at.desc())
        .limit(50)
    )
    items = (await db.execute(stmt)).scalars().all()
    unread_count = (
        await db.execute(
            select(func.count(Notification.id)).where(
                Notification.organization_id == ctx.organization.id,
                (Notification.user_id.is_(None)) | (Notification.user_id == ctx.user.id),
                Notification.is_read.is_(False),
            )
        )
    ).scalar() or 0

    return {
        "unread_count": unread_count,
        "items": [
            {
                "id": str(n.id),
                "title": n.title,
                "message": n.message,
                "severity": n.severity,
                "category": n.category,
                "resource_type": n.resource_type,
                "resource_id": n.resource_id,
                "is_read": n.is_read,
                "created_at": n.created_at.isoformat(),
            }
            for n in items
        ],
    }


@router.post("/{notification_id}/read")
async def mark_read(
    notification_id: uuid.UUID,
    ctx: AuthContext = Depends(get_auth_context),
    db: AsyncSession = Depends(get_db),
) -> dict[str, str]:
    notif = (
        await db.execute(
            select(Notification).where(
                Notification.id == notification_id,
                Notification.organization_id == ctx.organization.id,
            )
        )
    ).scalar_one_or_none()
    if notif is None:
        raise NotFoundError("Notification not found.")
    notif.is_read = True
    notif.read_at = utc_now()
    await db.commit()
    return {"status": "read"}


@router.post("/read-all")
async def mark_all_read(
    ctx: AuthContext = Depends(get_auth_context),
    db: AsyncSession = Depends(get_db),
) -> dict[str, str]:
    await db.execute(
        update(Notification)
        .where(
            Notification.organization_id == ctx.organization.id,
            (Notification.user_id.is_(None)) | (Notification.user_id == ctx.user.id),
            Notification.is_read.is_(False),
        )
        .values(is_read=True, read_at=utc_now())
    )
    await db.commit()
    return {"status": "all_read"}


@router.get("/preferences")
async def get_preferences(
    ctx: AuthContext = Depends(get_auth_context),
    db: AsyncSession = Depends(get_db),
) -> dict:
    pref = (
        await db.execute(
            select(NotificationPreference).where(
                NotificationPreference.organization_id == ctx.organization.id,
                NotificationPreference.user_id == ctx.user.id,
            )
        )
    ).scalar_one_or_none()
    if pref is None:
        return {
            "in_app_enabled": True,
            "email_enabled": False,
            "browser_enabled": False,
            "min_severity": "low",
        }
    return {
        "in_app_enabled": pref.in_app_enabled,
        "email_enabled": pref.email_enabled,
        "browser_enabled": pref.browser_enabled,
        "min_severity": pref.min_severity,
    }


@router.put("/preferences")
async def update_preferences(
    body: PreferenceUpdate,
    ctx: AuthContext = Depends(get_auth_context),
    db: AsyncSession = Depends(get_db),
) -> dict:
    pref = (
        await db.execute(
            select(NotificationPreference).where(
                NotificationPreference.organization_id == ctx.organization.id,
                NotificationPreference.user_id == ctx.user.id,
            )
        )
    ).scalar_one_or_none()
    if pref is None:
        pref = NotificationPreference(
            organization_id=ctx.organization.id,
            user_id=ctx.user.id,
        )
        db.add(pref)
    pref.in_app_enabled = body.in_app_enabled
    pref.email_enabled = body.email_enabled
    pref.browser_enabled = body.browser_enabled
    pref.min_severity = body.min_severity
    await db.commit()
    return body.model_dump()
