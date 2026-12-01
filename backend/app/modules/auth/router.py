from fastapi import APIRouter, Cookie, Depends, Request, Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.dependencies import AuthContext, get_auth_context
from app.core.rate_limit import check_rate_limit, get_client_ip
from app.core.session import get_db
from app.modules.auth.repository import AuthRepository
from app.modules.auth.schemas import (
    AcceptInvitationRequest,
    AuthMeResponse,
    LoginRequest,
    OrganizationSummary,
    PasswordForgotRequest,
    PasswordResetRequest,
    RefreshRequest,
    TokenResponse,
    UserSummary,
)
from app.modules.auth.service import AuthService

router = APIRouter(prefix="/auth", tags=["Authentication"])


def _set_refresh_cookie(response: Response, refresh_token: str) -> None:
    settings = get_settings()
    response.set_cookie(
        key=settings.refresh_cookie_name,
        value=refresh_token,
        httponly=True,
        samesite="lax",
        secure=settings.refresh_cookie_secure,
        max_age=settings.refresh_token_expire_days * 86400,
        path="/api/v1/auth",
    )


@router.post("/login", response_model=TokenResponse)
async def login(
    body: LoginRequest,
    request: Request,
    response: Response,
    db: AsyncSession = Depends(get_db),
) -> TokenResponse:
    ip = get_client_ip(request)
    await check_rate_limit(f"login:{ip}", limit=20, window_seconds=60)
    service = AuthService(db)
    result = await service.login(
        email=body.email,
        password=body.password,
        ip_address=ip,
        user_agent=request.headers.get("user-agent"),
        request_id=getattr(request.state, "request_id", "unknown"),
    )
    _set_refresh_cookie(response, result.refresh_token)
    return result


@router.post("/refresh", response_model=TokenResponse)
async def refresh_session(
    request: Request,
    response: Response,
    body: RefreshRequest | None = None,
    refresh_cookie: str | None = Cookie(default=None, alias="sentinelx_refresh"),
    db: AsyncSession = Depends(get_db),
) -> TokenResponse:
    raw_token = (
        (body.refresh_token if body and body.refresh_token else None) or refresh_cookie or ""
    )
    service = AuthService(db)
    result = await service.refresh(
        raw_refresh_token=raw_token,
        ip_address=get_client_ip(request),
        user_agent=request.headers.get("user-agent"),
        request_id=getattr(request.state, "request_id", "unknown"),
    )
    _set_refresh_cookie(response, result.refresh_token)
    return result


@router.post("/logout")
async def logout(
    request: Request,
    response: Response,
    body: RefreshRequest | None = None,
    refresh_cookie: str | None = Cookie(default=None, alias="sentinelx_refresh"),
    ctx: AuthContext = Depends(get_auth_context),
    db: AsyncSession = Depends(get_db),
) -> dict[str, str]:
    raw_token = (body.refresh_token if body and body.refresh_token else None) or refresh_cookie
    service = AuthService(db)
    await service.logout(
        raw_refresh_token=raw_token,
        user_id=ctx.user.id,
        org_id=ctx.organization.id,
        email=ctx.user.email,
        request_id=ctx.request_id,
        ip_address=ctx.ip_address,
    )
    response.delete_cookie(get_settings().refresh_cookie_name, path="/api/v1/auth")
    return {"status": "logged_out"}


@router.post("/logout-all")
async def logout_all(
    response: Response,
    ctx: AuthContext = Depends(get_auth_context),
    db: AsyncSession = Depends(get_db),
) -> dict[str, str]:
    service = AuthService(db)
    await service.logout_all(
        user_id=ctx.user.id,
        org_id=ctx.organization.id,
        email=ctx.user.email,
        request_id=ctx.request_id,
        ip_address=ctx.ip_address,
    )
    response.delete_cookie(get_settings().refresh_cookie_name, path="/api/v1/auth")
    return {"status": "all_sessions_revoked"}


@router.get("/me", response_model=AuthMeResponse)
async def get_me(
    ctx: AuthContext = Depends(get_auth_context),
    db: AsyncSession = Depends(get_db),
) -> AuthMeResponse:
    repo = AuthRepository(db)
    roles, perms = await repo.get_membership_roles_and_permissions(ctx.membership.id)
    return AuthMeResponse(
        user=UserSummary(
            id=ctx.user.id,
            email=ctx.user.email,
            full_name=ctx.user.full_name,
            is_active=ctx.user.is_active,
            last_login_at=ctx.user.last_login_at,
        ),
        organization=OrganizationSummary(
            id=ctx.organization.id,
            name=ctx.organization.name,
            slug=ctx.organization.slug,
        ),
        permissions=perms,
        roles=roles,
    )


@router.post("/password/forgot")
async def forgot_password(
    body: PasswordForgotRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
) -> dict[str, str | None]:
    ip = get_client_ip(request)
    await check_rate_limit(f"pwforgot:{ip}", limit=10, window_seconds=60)
    service = AuthService(db)
    dev_token = await service.forgot_password(
        email=body.email,
        request_id=getattr(request.state, "request_id", "unknown"),
        ip_address=ip,
    )
    return {
        "message": "If an account exists for that email, a reset instruction has been issued.",
        "dev_reset_token": dev_token,
    }


@router.post("/password/reset")
async def reset_password(
    body: PasswordResetRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
) -> dict[str, str]:
    service = AuthService(db)
    await service.reset_password(
        token=body.token,
        new_password=body.new_password,
        request_id=getattr(request.state, "request_id", "unknown"),
        ip_address=get_client_ip(request),
    )
    return {"status": "password_reset"}


@router.post("/invitations/accept", response_model=TokenResponse)
async def accept_invitation(
    body: AcceptInvitationRequest,
    request: Request,
    response: Response,
    db: AsyncSession = Depends(get_db),
) -> TokenResponse:
    service = AuthService(db)
    result = await service.accept_invitation(
        token=body.token,
        password=body.password,
        full_name=body.full_name,
        request_id=getattr(request.state, "request_id", "unknown"),
        ip_address=get_client_ip(request),
    )
    _set_refresh_cookie(response, result.refresh_token)
    return result
