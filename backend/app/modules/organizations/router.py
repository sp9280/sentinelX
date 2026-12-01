import uuid

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.dependencies import AuthContext, require_permission
from app.core.session import get_db
from app.modules.audit.service import write_audit_log

router = APIRouter(prefix="/organizations", tags=["Organizations"])


class OrganizationOut(BaseModel):
    id: uuid.UUID
    name: str
    slug: str
    is_active: bool
    retention_days: int
    description: str | None
    settings: dict


class OrganizationUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=150)
    retention_days: int | None = Field(default=None, ge=7, le=3650)
    description: str | None = None
    settings: dict | None = None


@router.get("/current", response_model=OrganizationOut)
async def get_current_organization(
    ctx: AuthContext = Depends(require_permission("dashboard.read")),
) -> OrganizationOut:
    org = ctx.organization
    return OrganizationOut(
        id=org.id,
        name=org.name,
        slug=org.slug,
        is_active=org.is_active,
        retention_days=org.retention_days,
        description=org.description,
        settings=org.settings,
    )


@router.patch("/current", response_model=OrganizationOut)
async def update_current_organization(
    body: OrganizationUpdate,
    ctx: AuthContext = Depends(require_permission("settings.manage")),
    db: AsyncSession = Depends(get_db),
) -> OrganizationOut:
    org = await db.get(type(ctx.organization), ctx.organization.id)
    assert org is not None
    if body.name is not None:
        org.name = body.name
    if body.retention_days is not None:
        org.retention_days = body.retention_days
    if body.description is not None:
        org.description = body.description
    if body.settings is not None:
        org.settings = {**(org.settings or {}), **body.settings}

    await write_audit_log(
        db,
        organization_id=org.id,
        actor_user_id=ctx.user.id,
        actor_email=ctx.user.email,
        action="organization.updated",
        resource_type="organization",
        resource_id=str(org.id),
        request_id=ctx.request_id,
        ip_address=ctx.ip_address,
        metadata=body.model_dump(exclude_none=True),
    )
    await db.commit()
    await db.refresh(org)
    return OrganizationOut(
        id=org.id,
        name=org.name,
        slug=org.slug,
        is_active=org.is_active,
        retention_days=org.retention_days,
        description=org.description,
        settings=org.settings,
    )
