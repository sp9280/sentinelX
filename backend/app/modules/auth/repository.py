import uuid

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import utc_now
from app.modules.access.models import MembershipRole, Permission, Role, RolePermission
from app.modules.auth.models import PasswordResetToken, RefreshSession
from app.modules.organizations.models import Organization
from app.modules.users.models import OrganizationMembership, User, UserInvitation


class AuthRepository:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def get_user_by_email(self, email: str) -> User | None:
        stmt = select(User).where(User.email == email.lower().strip())
        return (await self.db.execute(stmt)).scalar_one_or_none()

    async def get_user_by_id(self, user_id: uuid.UUID) -> User | None:
        return await self.db.get(User, user_id)

    async def get_default_membership(self, user_id: uuid.UUID) -> OrganizationMembership | None:
        stmt = (
            select(OrganizationMembership)
            .where(
                OrganizationMembership.user_id == user_id,
                OrganizationMembership.status == "ACTIVE",
            )
            .order_by(
                OrganizationMembership.is_default.desc(), OrganizationMembership.created_at.asc()
            )
        )
        return (await self.db.execute(stmt)).scalars().first()

    async def get_organization(self, org_id: uuid.UUID) -> Organization | None:
        return await self.db.get(Organization, org_id)

    async def get_membership_roles_and_permissions(
        self, membership_id: uuid.UUID
    ) -> tuple[list[str], list[str]]:
        role_stmt = (
            select(Role.name)
            .join(MembershipRole, MembershipRole.role_id == Role.id)
            .where(MembershipRole.membership_id == membership_id)
        )
        roles = list((await self.db.execute(role_stmt)).scalars().all())

        perm_stmt = (
            select(Permission.key)
            .join(RolePermission, RolePermission.permission_id == Permission.id)
            .join(MembershipRole, MembershipRole.role_id == RolePermission.role_id)
            .where(MembershipRole.membership_id == membership_id)
        )
        perms = sorted(set((await self.db.execute(perm_stmt)).scalars().all()))
        return roles, perms

    async def create_refresh_session(self, session_obj: RefreshSession) -> RefreshSession:
        self.db.add(session_obj)
        return session_obj

    async def get_refresh_session_by_hash(self, token_hash: str) -> RefreshSession | None:
        stmt = select(RefreshSession).where(RefreshSession.token_hash == token_hash)
        return (await self.db.execute(stmt)).scalar_one_or_none()

    async def revoke_token_family(self, family_id: uuid.UUID) -> None:
        stmt = (
            update(RefreshSession)
            .where(RefreshSession.family_id == family_id, RefreshSession.revoked_at.is_(None))
            .values(revoked_at=utc_now())
        )
        await self.db.execute(stmt)

    async def revoke_all_user_sessions(self, user_id: uuid.UUID) -> None:
        stmt = (
            update(RefreshSession)
            .where(RefreshSession.user_id == user_id, RefreshSession.revoked_at.is_(None))
            .values(revoked_at=utc_now())
        )
        await self.db.execute(stmt)

    async def create_password_reset_token(
        self, token_obj: PasswordResetToken
    ) -> PasswordResetToken:
        self.db.add(token_obj)
        return token_obj

    async def get_password_reset_by_hash(self, token_hash: str) -> PasswordResetToken | None:
        stmt = select(PasswordResetToken).where(PasswordResetToken.token_hash == token_hash)
        return (await self.db.execute(stmt)).scalar_one_or_none()

    async def get_invitation_by_hash(self, token_hash: str) -> UserInvitation | None:
        stmt = select(UserInvitation).where(UserInvitation.token_hash == token_hash)
        return (await self.db.execute(stmt)).scalar_one_or_none()

    async def get_membership(
        self, org_id: uuid.UUID, user_id: uuid.UUID
    ) -> OrganizationMembership | None:
        stmt = select(OrganizationMembership).where(
            OrganizationMembership.organization_id == org_id,
            OrganizationMembership.user_id == user_id,
        )
        return (await self.db.execute(stmt)).scalar_one_or_none()
