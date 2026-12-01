import os
from collections.abc import AsyncGenerator

import httpx
import pytest_asyncio
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

os.environ["APP_ENV"] = "test"
os.environ["JWT_SECRET"] = "test-jwt-secret-key-must-be-at-least-32-chars-long"

from app.core import models_registry  # noqa: F401
from app.core.database import Base
from app.core.permissions import PERMISSIONS, SYSTEM_ROLES
from app.core.security import hash_password
from app.core.session import get_db
from app.main import app
from app.modules.access.models import MembershipRole, Permission, Role, RolePermission
from app.modules.organizations.models import Organization
from app.modules.users.models import OrganizationMembership, User


@pytest_asyncio.fixture
async def test_session_factory(tmp_path):
    db_file = tmp_path / "test_sentinelx.db"
    engine = create_async_engine(f"sqlite+aiosqlite:///{db_file}", echo=False)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    factory = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)

    async def _override_get_db() -> AsyncGenerator[AsyncSession, None]:
        async with factory() as session:
            yield session

    app.dependency_overrides[get_db] = _override_get_db
    yield factory
    app.dependency_overrides.clear()
    await engine.dispose()


@pytest_asyncio.fixture
async def seeded_env(test_session_factory):
    async with test_session_factory() as db:
        perm_map = {}
        for key, desc in PERMISSIONS.items():
            p = Permission(key=key, description=desc)
            db.add(p)
            await db.flush()
            perm_map[key] = p

        role_map = {}
        for role_name, cfg in SYSTEM_ROLES.items():
            r = Role(name=role_name, description=cfg["description"], is_system=True)
            db.add(r)
            await db.flush()
            for pkey in cfg["permissions"]:
                db.add(RolePermission(role_id=r.id, permission_id=perm_map[pkey].id))
            role_map[role_name] = r

        org_a = Organization(name="Org Alpha", slug="org-alpha")
        org_b = Organization(name="Org Beta", slug="org-beta")
        db.add_all([org_a, org_b])
        await db.flush()

        owner_a = User(
            email="owner-a@sentinelx.example.com",
            full_name="Owner Alpha",
            password_hash=hash_password("StrongPass!123"),
            is_active=True,
        )
        analyst_a = User(
            email="analyst-a@sentinelx.example.com",
            full_name="Analyst Alpha",
            password_hash=hash_password("StrongPass!123"),
            is_active=True,
        )
        auditor_a = User(
            email="auditor-a@sentinelx.example.com",
            full_name="Auditor Alpha",
            password_hash=hash_password("StrongPass!123"),
            is_active=True,
        )
        owner_b = User(
            email="owner-b@sentinelx.example.com",
            full_name="Owner Beta",
            password_hash=hash_password("StrongPass!123"),
            is_active=True,
        )
        db.add_all([owner_a, analyst_a, auditor_a, owner_b])
        await db.flush()

        for user, org, role_name in [
            (owner_a, org_a, "Organization Owner"),
            (analyst_a, org_a, "Security Analyst"),
            (auditor_a, org_a, "Read-Only Auditor"),
            (owner_b, org_b, "Organization Owner"),
        ]:
            mem = OrganizationMembership(organization_id=org.id, user_id=user.id, status="ACTIVE")
            db.add(mem)
            await db.flush()
            db.add(MembershipRole(membership_id=mem.id, role_id=role_map[role_name].id))

        await db.commit()
        return {
            "org_a_id": org_a.id,
            "org_b_id": org_b.id,
            "owner_a_email": owner_a.email,
            "analyst_a_email": analyst_a.email,
            "auditor_a_email": auditor_a.email,
            "owner_b_email": owner_b.email,
            "password": "StrongPass!123",
        }


@pytest_asyncio.fixture
async def client(seeded_env) -> AsyncGenerator[httpx.AsyncClient, None]:
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as ac:
        yield ac


async def login_user(client: httpx.AsyncClient, email: str, password: str) -> dict:
    resp = await client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert resp.status_code == 200, resp.text
    return resp.json()
