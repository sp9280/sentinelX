import uuid
from datetime import datetime, timedelta

from fastapi import APIRouter, Depends
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import utc_now
from app.core.dependencies import AuthContext, require_permission
from app.core.exceptions import ConflictError, NotFoundError
from app.core.security import generate_secure_token, hash_token
from app.core.session import get_db
from app.modules.access.models import MembershipRole, Role
from app.modules.audit.service import write_audit_log
from app.modules.users.models import OrganizationMembership, User, UserInvitation

router = APIRouter(prefix="/users", tags=["Users"])


class OrgUserOut(BaseModel):
    id: uuid.UUID
    email: str
    full_name: str
    is_active: bool
    membership_status: str
    roles: list[str]
    last_login_at: datetime | None


class InviteUserRequest(BaseModel):
    email: EmailStr
    full_name: str = Field(min_length=2, max_length=150)
    role_id: uuid.UUID


class InvitationOut(BaseModel):
    id: uuid.UUID
    email: str
    full_name: str
    role_id: uuid.UUID
    expires_at: datetime
    accepted_at: datetime | None
    revoked_at: datetime | None
    dev_token: str | None = None


class UpdateUserRequest(BaseModel):
    full_name: str | None = Field(default=None, min_length=2, max_length=150)
    is_active: bool | None = None
    role_id: uuid.UUID | None = None


@router.get("", response_model=list[OrgUserOut])
async def list_users(
    ctx: AuthContext = Depends(require_permission("users.read")),
    db: AsyncSession = Depends(get_db),
) -> list[OrgUserOut]:
    stmt = (
        select(User, OrganizationMembership)
        .join(OrganizationMembership, OrganizationMembership.user_id == User.id)
        .where(OrganizationMembership.organization_id == ctx.organization.id)
        .order_by(User.created_at.asc())
    )
    rows = (await db.execute(stmt)).all()
    result = []
    for user, mem in rows:
        role_stmt = (
            select(Role.name)
            .join(MembershipRole, MembershipRole.role_id == Role.id)
            .where(MembershipRole.membership_id == mem.id)
        )
        roles = list((await db.execute(role_stmt)).scalars().all())
        result.append(
            OrgUserOut(
                id=user.id,
                email=user.email,
                full_name=user.full_name,
                is_active=user.is_active,
                membership_status=mem.status,
                roles=roles,
                last_login_at=user.last_login_at,
            )
        )
    return result


@router.get("/invitations", response_model=list[InvitationOut])
async def list_invitations(
    ctx: AuthContext = Depends(require_permission("users.read")),
    db: AsyncSession = Depends(get_db),
) -> list[InvitationOut]:
    stmt = (
        select(UserInvitation)
        .where(UserInvitation.organization_id == ctx.organization.id)
        .order_by(UserInvitation.created_at.desc())
    )
    invs = (await db.execute(stmt)).scalars().all()
    return [
        InvitationOut(
            id=i.id,
            email=i.email,
            full_name=i.full_name,
            role_id=i.role_id,
            expires_at=i.expires_at,
            accepted_at=i.accepted_at,
            revoked_at=i.revoked_at,
        )
        for i in invs
    ]


@router.post("/invitations", response_model=InvitationOut, status_code=201)
async def create_invitation(
    body: InviteUserRequest,
    ctx: AuthContext = Depends(require_permission("users.manage")),
    db: AsyncSession = Depends(get_db),
) -> InvitationOut:
    role = await db.get(Role, body.role_id)
    if role is None or (role.organization_id not in (None, ctx.organization.id)):
        raise NotFoundError("Role not found.")

    existing = (
        await db.execute(
            select(User)
            .join(OrganizationMembership, OrganizationMembership.user_id == User.id)
            .where(
                User.email == body.email.lower().strip(),
                OrganizationMembership.organization_id == ctx.organization.id,
            )
        )
    ).scalar_one_or_none()
    if existing is not None:
        raise ConflictError("User is already a member of this organization.")

    raw_token = generate_secure_token(32)
    inv = UserInvitation(
        organization_id=ctx.organization.id,
        email=body.email.lower().strip(),
        full_name=body.full_name,
        role_id=role.id,
        token_hash=hash_token(raw_token),
        invited_by_user_id=ctx.user.id,
        expires_at=utc_now() + timedelta(days=7),
    )
    db.add(inv)
    await db.flush()
    await write_audit_log(
        db,
        organization_id=ctx.organization.id,
        actor_user_id=ctx.user.id,
        actor_email=ctx.user.email,
        action="users.invited",
        resource_type="user_invitation",
        resource_id=str(inv.id),
        request_id=ctx.request_id,
        ip_address=ctx.ip_address,
        metadata={"invited_email": inv.email, "role": role.name},
    )
    await db.commit()
    return InvitationOut(
        id=inv.id,
        email=inv.email,
        full_name=inv.full_name,
        role_id=inv.role_id,
        expires_at=inv.expires_at,
        accepted_at=inv.accepted_at,
        revoked_at=inv.revoked_at,
        dev_token=raw_token,
    )


@router.post("/invitations/{invitation_id}/revoke")
async def revoke_invitation(
    invitation_id: uuid.UUID,
    ctx: AuthContext = Depends(require_permission("users.manage")),
    db: AsyncSession = Depends(get_db),
) -> dict[str, str]:
    inv = (
        await db.execute(
            select(UserInvitation).where(
                UserInvitation.id == invitation_id,
                UserInvitation.organization_id == ctx.organization.id,
            )
        )
    ).scalar_one_or_none()
    if inv is None:
        raise NotFoundError("Invitation not found.")
    inv.revoked_at = utc_now()
    await write_audit_log(
        db,
        organization_id=ctx.organization.id,
        actor_user_id=ctx.user.id,
        actor_email=ctx.user.email,
        action="users.invitation_revoked",
        resource_type="user_invitation",
        resource_id=str(inv.id),
        request_id=ctx.request_id,
        ip_address=ctx.ip_address,
    )
    await db.commit()
    return {"status": "revoked"}


@router.patch("/{user_id}", response_model=OrgUserOut)
async def update_user(
    user_id: uuid.UUID,
    body: UpdateUserRequest,
    ctx: AuthContext = Depends(require_permission("users.manage")),
    db: AsyncSession = Depends(get_db),
) -> OrgUserOut:
    stmt = (
        select(User, OrganizationMembership)
        .join(OrganizationMembership, OrganizationMembership.user_id == User.id)
        .where(
            User.id == user_id,
            OrganizationMembership.organization_id == ctx.organization.id,
        )
    )
    row = (await db.execute(stmt)).first()
    if row is None:
        raise NotFoundError("User not found in this organization.")
    user, mem = row

    if body.full_name is not None:
        user.full_name = body.full_name
    if body.is_active is not None:
        user.is_active = body.is_active
        mem.status = "ACTIVE" if body.is_active else "DISABLED"
    if body.role_id is not None:
        role = await db.get(Role, body.role_id)
        if role is None or (role.organization_id not in (None, ctx.organization.id)):
            raise NotFoundError("Role not found.")
        await db.execute(delete(MembershipRole).where(MembershipRole.membership_id == mem.id))
        db.add(MembershipRole(membership_id=mem.id, role_id=role.id))

    await write_audit_log(
        db,
        organization_id=ctx.organization.id,
        actor_user_id=ctx.user.id,
        actor_email=ctx.user.email,
        action="users.updated",
        resource_type="user",
        resource_id=str(user.id),
        request_id=ctx.request_id,
        ip_address=ctx.ip_address,
        metadata=body.model_dump(exclude_none=True, mode="json"),
    )
    await db.commit()

    role_stmt = (
        select(Role.name)
        .join(MembershipRole, MembershipRole.role_id == Role.id)
        .where(MembershipRole.membership_id == mem.id)
    )
    roles = list((await db.execute(role_stmt)).scalars().all())
    return OrgUserOut(
        id=user.id,
        email=user.email,
        full_name=user.full_name,
        is_active=user.is_active,
        membership_status=mem.status,
        roles=roles,
        last_login_at=user.last_login_at,
    )
