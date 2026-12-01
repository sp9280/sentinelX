import uuid
from dataclasses import dataclass

import jwt
from fastapi import Depends, Header, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import AuthenticationError, AuthorizationError
from app.core.security import decode_access_token, hash_token
from app.core.session import get_db
from app.modules.access.models import MembershipRole, Permission, RolePermission
from app.modules.assets.models import IngestionSource, SourceCredential
from app.modules.organizations.models import Organization
from app.modules.users.models import OrganizationMembership, User

bearer_scheme = HTTPBearer(auto_error=False)


@dataclass
class AuthContext:
    user: User
    organization: Organization
    membership: OrganizationMembership
    permissions: set[str]
    request_id: str
    ip_address: str | None


@dataclass
class SourceAuthContext:
    organization_id: uuid.UUID
    source: IngestionSource
    credential: SourceCredential
    request_id: str


async def get_auth_context(
    request: Request,
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: AsyncSession = Depends(get_db),
) -> AuthContext:
    if credentials is None or not credentials.credentials:
        raise AuthenticationError("Missing bearer access token.")

    try:
        payload = decode_access_token(credentials.credentials)
    except jwt.ExpiredSignatureError as exc:
        raise AuthenticationError("Access token has expired.") from exc
    except jwt.InvalidTokenError as exc:
        raise AuthenticationError("Invalid access token.") from exc

    if payload.get("type") != "access":
        raise AuthenticationError("Invalid token type.")

    try:
        user_id = uuid.UUID(payload["sub"])
        org_id = uuid.UUID(payload["org"])
    except (KeyError, ValueError) as exc:
        raise AuthenticationError("Malformed token claims.") from exc

    user = await db.get(User, user_id)
    if user is None or not user.is_active:
        raise AuthenticationError("User account is inactive or does not exist.")

    org = await db.get(Organization, org_id)
    if org is None or not org.is_active:
        raise AuthenticationError("Organization is inactive or does not exist.")

    membership_stmt = select(OrganizationMembership).where(
        OrganizationMembership.user_id == user.id,
        OrganizationMembership.organization_id == org.id,
        OrganizationMembership.status == "ACTIVE",
    )
    membership = (await db.execute(membership_stmt)).scalar_one_or_none()
    if membership is None:
        raise AuthorizationError("Active organization membership not found.")

    perm_stmt = (
        select(Permission.key)
        .join(RolePermission, RolePermission.permission_id == Permission.id)
        .join(MembershipRole, MembershipRole.role_id == RolePermission.role_id)
        .where(MembershipRole.membership_id == membership.id)
    )
    perms = set((await db.execute(perm_stmt)).scalars().all())

    return AuthContext(
        user=user,
        organization=org,
        membership=membership,
        permissions=perms,
        request_id=getattr(request.state, "request_id", "unknown"),
        ip_address=request.client.host if request.client else None,
    )


def require_permission(permission_key: str):
    async def _checker(ctx: AuthContext = Depends(get_auth_context)) -> AuthContext:
        if permission_key not in ctx.permissions:
            raise AuthorizationError(f"Missing required permission: {permission_key}")
        return ctx

    return _checker


async def get_source_context(
    request: Request,
    x_source_key: str | None = Header(default=None, alias="X-Source-Key"),
    db: AsyncSession = Depends(get_db),
) -> SourceAuthContext:
    if not x_source_key:
        raise AuthenticationError("Missing X-Source-Key header.")

    key_hash = hash_token(x_source_key)
    cred_stmt = select(SourceCredential).where(
        SourceCredential.key_hash == key_hash,
        SourceCredential.is_active.is_(True),
        SourceCredential.revoked_at.is_(None),
    )
    cred = (await db.execute(cred_stmt)).scalar_one_or_none()
    if cred is None:
        raise AuthenticationError("Invalid or revoked source credential.")

    source = await db.get(IngestionSource, cred.source_id)
    if source is None or not source.is_active:
        raise AuthenticationError("Ingestion source is inactive.")

    return SourceAuthContext(
        organization_id=cred.organization_id,
        source=source,
        credential=cred,
        request_id=getattr(request.state, "request_id", "unknown"),
    )
