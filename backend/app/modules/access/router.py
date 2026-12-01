import uuid
from datetime import datetime

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import utc_now
from app.core.dependencies import AuthContext, require_permission
from app.core.exceptions import NotFoundError
from app.core.security import generate_secure_token, hash_token
from app.core.session import get_db
from app.modules.access.models import ApiCredential, Permission, Role, RolePermission
from app.modules.audit.service import write_audit_log

router = APIRouter(tags=["Access Control"])


class RoleOut(BaseModel):
    id: uuid.UUID
    name: str
    description: str | None
    is_system: bool
    permissions: list[str]


class PermissionOut(BaseModel):
    id: uuid.UUID
    key: str
    description: str


class ApiCredentialCreate(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    scopes: list[str] = Field(default_factory=list)


class ApiCredentialOut(BaseModel):
    id: uuid.UUID
    name: str
    key_prefix: str
    scopes: dict
    last_used_at: datetime | None
    revoked_at: datetime | None
    created_at: datetime
    raw_key: str | None = None


@router.get("/roles", response_model=list[RoleOut])
async def list_roles(
    ctx: AuthContext = Depends(require_permission("users.read")),
    db: AsyncSession = Depends(get_db),
) -> list[RoleOut]:
    stmt = select(Role).where(
        (Role.organization_id.is_(None)) | (Role.organization_id == ctx.organization.id)
    )
    roles = (await db.execute(stmt)).scalars().all()
    result = []
    for r in roles:
        perm_stmt = (
            select(Permission.key)
            .join(RolePermission, RolePermission.permission_id == Permission.id)
            .where(RolePermission.role_id == r.id)
        )
        perms = sorted((await db.execute(perm_stmt)).scalars().all())
        result.append(
            RoleOut(
                id=r.id,
                name=r.name,
                description=r.description,
                is_system=r.is_system,
                permissions=perms,
            )
        )
    return result


@router.get("/permissions", response_model=list[PermissionOut])
async def list_permissions(
    ctx: AuthContext = Depends(require_permission("users.read")),
    db: AsyncSession = Depends(get_db),
) -> list[PermissionOut]:
    perms = (await db.execute(select(Permission).order_by(Permission.key))).scalars().all()
    return [PermissionOut(id=p.id, key=p.key, description=p.description) for p in perms]


@router.get("/api-credentials", response_model=list[ApiCredentialOut])
async def list_api_credentials(
    ctx: AuthContext = Depends(require_permission("settings.manage")),
    db: AsyncSession = Depends(get_db),
) -> list[ApiCredentialOut]:
    stmt = (
        select(ApiCredential)
        .where(ApiCredential.organization_id == ctx.organization.id)
        .order_by(ApiCredential.created_at.desc())
    )
    creds = (await db.execute(stmt)).scalars().all()
    return [
        ApiCredentialOut(
            id=c.id,
            name=c.name,
            key_prefix=c.key_prefix,
            scopes=c.scopes,
            last_used_at=c.last_used_at,
            revoked_at=c.revoked_at,
            created_at=c.created_at,
        )
        for c in creds
    ]


@router.post("/api-credentials", response_model=ApiCredentialOut, status_code=201)
async def create_api_credential(
    body: ApiCredentialCreate,
    ctx: AuthContext = Depends(require_permission("settings.manage")),
    db: AsyncSession = Depends(get_db),
) -> ApiCredentialOut:
    raw_key = f"sx_{generate_secure_token(32)}"
    cred = ApiCredential(
        organization_id=ctx.organization.id,
        created_by_user_id=ctx.user.id,
        name=body.name,
        key_prefix=raw_key[:10],
        key_hash=hash_token(raw_key),
        scopes={"permissions": body.scopes},
    )
    db.add(cred)
    await db.flush()
    await write_audit_log(
        db,
        organization_id=ctx.organization.id,
        actor_user_id=ctx.user.id,
        actor_email=ctx.user.email,
        action="api_credential.created",
        resource_type="api_credential",
        resource_id=str(cred.id),
        request_id=ctx.request_id,
        ip_address=ctx.ip_address,
        metadata={"name": cred.name, "key_prefix": cred.key_prefix},
    )
    await db.commit()
    return ApiCredentialOut(
        id=cred.id,
        name=cred.name,
        key_prefix=cred.key_prefix,
        scopes=cred.scopes,
        last_used_at=cred.last_used_at,
        revoked_at=cred.revoked_at,
        created_at=cred.created_at,
        raw_key=raw_key,
    )


@router.post("/api-credentials/{credential_id}/revoke")
async def revoke_api_credential(
    credential_id: uuid.UUID,
    ctx: AuthContext = Depends(require_permission("settings.manage")),
    db: AsyncSession = Depends(get_db),
) -> dict[str, str]:
    cred = (
        await db.execute(
            select(ApiCredential).where(
                ApiCredential.id == credential_id,
                ApiCredential.organization_id == ctx.organization.id,
            )
        )
    ).scalar_one_or_none()
    if cred is None:
        raise NotFoundError("API credential not found.")
    cred.revoked_at = utc_now()
    await write_audit_log(
        db,
        organization_id=ctx.organization.id,
        actor_user_id=ctx.user.id,
        actor_email=ctx.user.email,
        action="api_credential.revoked",
        resource_type="api_credential",
        resource_id=str(cred.id),
        request_id=ctx.request_id,
        ip_address=ctx.ip_address,
    )
    await db.commit()
    return {"status": "revoked"}
