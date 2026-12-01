import uuid
from datetime import datetime

from pydantic import BaseModel, EmailStr, Field


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=256)


class RefreshRequest(BaseModel):
    refresh_token: str | None = None


class PasswordForgotRequest(BaseModel):
    email: EmailStr


class PasswordResetRequest(BaseModel):
    token: str = Field(min_length=16, max_length=256)
    new_password: str = Field(min_length=10, max_length=256)


class AcceptInvitationRequest(BaseModel):
    token: str = Field(min_length=16, max_length=256)
    password: str = Field(min_length=10, max_length=256)
    full_name: str | None = Field(default=None, min_length=2, max_length=150)


class UserSummary(BaseModel):
    id: uuid.UUID
    email: str
    full_name: str
    is_active: bool
    last_login_at: datetime | None


class OrganizationSummary(BaseModel):
    id: uuid.UUID
    name: str
    slug: str


class AuthMeResponse(BaseModel):
    user: UserSummary
    organization: OrganizationSummary
    permissions: list[str]
    roles: list[str]


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int
    user: UserSummary
    organization: OrganizationSummary
    permissions: list[str]
