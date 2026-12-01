import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.database import utc_now
from app.core.exceptions import AuthenticationError, ValidationError
from app.core.security import (
    create_access_token,
    generate_secure_token,
    hash_password,
    hash_token,
    verify_password,
)
from app.modules.access.models import MembershipRole
from app.modules.audit.service import write_audit_log
from app.modules.auth.models import PasswordResetToken, RefreshSession
from app.modules.auth.repository import AuthRepository
from app.modules.auth.schemas import OrganizationSummary, TokenResponse, UserSummary
from app.modules.users.models import OrganizationMembership, User


def _ensure_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=UTC)
    return dt


class AuthService:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db
        self.repo = AuthRepository(db)
        self.settings = get_settings()

    async def login(
        self,
        *,
        email: str,
        password: str,
        ip_address: str | None,
        user_agent: str | None,
        request_id: str,
    ) -> TokenResponse:
        user = await self.repo.get_user_by_email(email)
        now = utc_now()

        if user is None:
            await write_audit_log(
                self.db,
                organization_id=None,
                actor_user_id=None,
                actor_email=email.lower().strip(),
                action="auth.login_failed",
                resource_type="user",
                request_id=request_id,
                ip_address=ip_address,
                metadata={"reason": "invalid_credentials"},
            )
            await self.db.commit()
            raise AuthenticationError("Invalid email or password.")

        if not user.is_active:
            raise AuthenticationError("Account is disabled.")

        if user.locked_until and _ensure_utc(user.locked_until) > now:
            raise AuthenticationError(
                "Account is temporarily locked due to repeated failed attempts."
            )

        if not verify_password(password, user.password_hash):
            user.failed_login_count += 1
            if user.failed_login_count >= 5:
                user.locked_until = now + timedelta(minutes=15)
            await write_audit_log(
                self.db,
                organization_id=None,
                actor_user_id=user.id,
                actor_email=user.email,
                action="auth.login_failed",
                resource_type="user",
                resource_id=str(user.id),
                request_id=request_id,
                ip_address=ip_address,
                metadata={"failed_count": user.failed_login_count},
            )
            await self.db.commit()
            raise AuthenticationError("Invalid email or password.")

        membership = await self.repo.get_default_membership(user.id)
        if membership is None:
            raise AuthenticationError("No active organization membership.")

        org = await self.repo.get_organization(membership.organization_id)
        if org is None or not org.is_active:
            raise AuthenticationError("Organization is inactive.")

        user.failed_login_count = 0
        user.locked_until = None
        user.last_login_at = now

        raw_refresh = generate_secure_token(48)
        family_id = uuid.uuid4()
        refresh_session = RefreshSession(
            user_id=user.id,
            organization_id=org.id,
            family_id=family_id,
            token_hash=hash_token(raw_refresh),
            expires_at=now + timedelta(days=self.settings.refresh_token_expire_days),
            ip_address=ip_address,
            user_agent=user_agent[:512] if user_agent else None,
        )
        await self.repo.create_refresh_session(refresh_session)

        _, permissions = await self.repo.get_membership_roles_and_permissions(membership.id)
        access_token = create_access_token(
            user_id=user.id,
            organization_id=org.id,
            email=user.email,
        )

        await write_audit_log(
            self.db,
            organization_id=org.id,
            actor_user_id=user.id,
            actor_email=user.email,
            action="auth.login_success",
            resource_type="session",
            resource_id=str(refresh_session.id),
            request_id=request_id,
            ip_address=ip_address,
        )
        await self.db.commit()

        return TokenResponse(
            access_token=access_token,
            refresh_token=raw_refresh,
            expires_in=self.settings.access_token_expire_minutes * 60,
            user=UserSummary(
                id=user.id,
                email=user.email,
                full_name=user.full_name,
                is_active=user.is_active,
                last_login_at=user.last_login_at,
            ),
            organization=OrganizationSummary(id=org.id, name=org.name, slug=org.slug),
            permissions=permissions,
        )

    async def refresh(
        self,
        *,
        raw_refresh_token: str,
        ip_address: str | None,
        user_agent: str | None,
        request_id: str,
    ) -> TokenResponse:
        if not raw_refresh_token:
            raise AuthenticationError("Missing refresh token.")

        token_hash = hash_token(raw_refresh_token)
        session = await self.repo.get_refresh_session_by_hash(token_hash)
        if session is None:
            raise AuthenticationError("Invalid refresh token.")

        now = utc_now()
        if session.revoked_at is not None:
            await self.repo.revoke_token_family(session.family_id)
            await self.db.commit()
            raise AuthenticationError("Refresh session has been revoked.")

        if session.used_at is not None:
            # Refresh token reuse detected — revoke entire family
            await self.repo.revoke_token_family(session.family_id)
            await write_audit_log(
                self.db,
                organization_id=session.organization_id,
                actor_user_id=session.user_id,
                actor_email=None,
                action="auth.refresh_reuse_detected",
                resource_type="session_family",
                resource_id=str(session.family_id),
                request_id=request_id,
                ip_address=ip_address,
            )
            await self.db.commit()
            raise AuthenticationError("Refresh token reuse detected. Session family revoked.")

        if _ensure_utc(session.expires_at) <= now:
            raise AuthenticationError("Refresh token has expired.")

        user = await self.repo.get_user_by_id(session.user_id)
        if user is None or not user.is_active:
            raise AuthenticationError("User account is inactive.")

        org = await self.repo.get_organization(session.organization_id)
        if org is None or not org.is_active:
            raise AuthenticationError("Organization is inactive.")

        membership = await self.repo.get_membership(org.id, user.id)
        if membership is None or membership.status != "ACTIVE":
            raise AuthenticationError("Membership is inactive.")

        session.used_at = now
        new_raw_refresh = generate_secure_token(48)
        new_session = RefreshSession(
            user_id=user.id,
            organization_id=org.id,
            family_id=session.family_id,
            token_hash=hash_token(new_raw_refresh),
            expires_at=now + timedelta(days=self.settings.refresh_token_expire_days),
            ip_address=ip_address,
            user_agent=user_agent[:512] if user_agent else None,
        )
        await self.repo.create_refresh_session(new_session)

        _, permissions = await self.repo.get_membership_roles_and_permissions(membership.id)
        access_token = create_access_token(
            user_id=user.id,
            organization_id=org.id,
            email=user.email,
        )
        await self.db.commit()

        return TokenResponse(
            access_token=access_token,
            refresh_token=new_raw_refresh,
            expires_in=self.settings.access_token_expire_minutes * 60,
            user=UserSummary(
                id=user.id,
                email=user.email,
                full_name=user.full_name,
                is_active=user.is_active,
                last_login_at=user.last_login_at,
            ),
            organization=OrganizationSummary(id=org.id, name=org.name, slug=org.slug),
            permissions=permissions,
        )

    async def logout(
        self,
        *,
        raw_refresh_token: str | None,
        user_id: uuid.UUID | None,
        org_id: uuid.UUID | None,
        email: str | None,
        request_id: str,
        ip_address: str | None,
    ) -> None:
        if raw_refresh_token:
            session = await self.repo.get_refresh_session_by_hash(hash_token(raw_refresh_token))
            if session and session.revoked_at is None:
                session.revoked_at = utc_now()
        await write_audit_log(
            self.db,
            organization_id=org_id,
            actor_user_id=user_id,
            actor_email=email,
            action="auth.logout",
            resource_type="session",
            request_id=request_id,
            ip_address=ip_address,
        )
        await self.db.commit()

    async def logout_all(
        self,
        *,
        user_id: uuid.UUID,
        org_id: uuid.UUID,
        email: str,
        request_id: str,
        ip_address: str | None,
    ) -> None:
        await self.repo.revoke_all_user_sessions(user_id)
        await write_audit_log(
            self.db,
            organization_id=org_id,
            actor_user_id=user_id,
            actor_email=email,
            action="auth.logout_all",
            resource_type="user",
            resource_id=str(user_id),
            request_id=request_id,
            ip_address=ip_address,
        )
        await self.db.commit()

    async def forgot_password(
        self, *, email: str, request_id: str, ip_address: str | None
    ) -> str | None:
        user = await self.repo.get_user_by_email(email)
        if user is None or not user.is_active:
            return None
        raw_token = generate_secure_token(32)
        reset = PasswordResetToken(
            user_id=user.id,
            token_hash=hash_token(raw_token),
            expires_at=utc_now() + timedelta(hours=1),
        )
        await self.repo.create_password_reset_token(reset)
        await write_audit_log(
            self.db,
            organization_id=None,
            actor_user_id=user.id,
            actor_email=user.email,
            action="auth.password_reset_requested",
            resource_type="user",
            resource_id=str(user.id),
            request_id=request_id,
            ip_address=ip_address,
        )
        await self.db.commit()
        return raw_token if self.settings.app_env != "production" else None

    async def reset_password(
        self, *, token: str, new_password: str, request_id: str, ip_address: str | None
    ) -> None:
        record = await self.repo.get_password_reset_by_hash(hash_token(token))
        now = utc_now()
        if record is None or record.used_at is not None or _ensure_utc(record.expires_at) <= now:
            raise ValidationError("Invalid or expired password reset token.")

        user = await self.repo.get_user_by_id(record.user_id)
        if user is None or not user.is_active:
            raise ValidationError("User account is unavailable.")

        user.password_hash = hash_password(new_password)
        user.failed_login_count = 0
        user.locked_until = None
        record.used_at = now
        await self.repo.revoke_all_user_sessions(user.id)
        await write_audit_log(
            self.db,
            organization_id=None,
            actor_user_id=user.id,
            actor_email=user.email,
            action="auth.password_reset_completed",
            resource_type="user",
            resource_id=str(user.id),
            request_id=request_id,
            ip_address=ip_address,
        )
        await self.db.commit()

    async def accept_invitation(
        self,
        *,
        token: str,
        password: str,
        full_name: str | None,
        request_id: str,
        ip_address: str | None,
    ) -> TokenResponse:
        inv = await self.repo.get_invitation_by_hash(hash_token(token))
        now = utc_now()
        if (
            inv is None
            or inv.accepted_at is not None
            or inv.revoked_at is not None
            or _ensure_utc(inv.expires_at) <= now
        ):
            raise ValidationError("Invalid or expired invitation token.")

        user = await self.repo.get_user_by_email(inv.email)
        if user is None:
            user = User(
                email=inv.email.lower().strip(),
                full_name=full_name or inv.full_name,
                password_hash=hash_password(password),
                is_active=True,
                is_verified=True,
            )
            self.db.add(user)
            await self.db.flush()
        else:
            user.password_hash = hash_password(password)
            if full_name:
                user.full_name = full_name

        membership = await self.repo.get_membership(inv.organization_id, user.id)
        if membership is None:
            membership = OrganizationMembership(
                organization_id=inv.organization_id,
                user_id=user.id,
                status="ACTIVE",
                is_default=True,
            )
            self.db.add(membership)
            await self.db.flush()

        self.db.add(MembershipRole(membership_id=membership.id, role_id=inv.role_id))
        inv.accepted_at = now
        await write_audit_log(
            self.db,
            organization_id=inv.organization_id,
            actor_user_id=user.id,
            actor_email=user.email,
            action="users.invitation_accepted",
            resource_type="user_invitation",
            resource_id=str(inv.id),
            request_id=request_id,
            ip_address=ip_address,
        )
        await self.db.commit()

        return await self.login(
            email=user.email,
            password=password,
            ip_address=ip_address,
            user_agent="invitation-acceptance",
            request_id=request_id,
        )
