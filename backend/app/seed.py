"""Deterministic seed script for SentinelX local development and demo."""

import asyncio

from sqlalchemy import select

from app.core import models_registry  # noqa: F401
from app.core.database import Base
from app.core.permissions import PERMISSIONS, SYSTEM_ROLES
from app.core.security import hash_password
from app.core.session import get_engine, get_session_factory
from app.modules.access.models import MembershipRole, Permission, Role, RolePermission
from app.modules.assets.models import Asset, IngestionSource
from app.modules.detection.models import DetectionRule
from app.modules.events.fixture_generator import generate_synthetic_events
from app.modules.events.schemas import RawEventInput
from app.modules.events.service import EventService
from app.modules.intelligence.models import ThreatIndicator
from app.modules.organizations.models import Organization
from app.modules.users.models import OrganizationMembership, User


async def seed_database() -> None:
    engine = get_engine()
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    factory = get_session_factory()
    async with factory() as db:
        # 1. Seed permissions
        perm_map: dict[str, Permission] = {}
        for key, desc in PERMISSIONS.items():
            p = (
                await db.execute(select(Permission).where(Permission.key == key))
            ).scalar_one_or_none()
            if p is None:
                p = Permission(key=key, description=desc)
                db.add(p)
                await db.flush()
            perm_map[key] = p

        # 2. Seed system roles
        role_map: dict[str, Role] = {}
        for role_name, cfg in SYSTEM_ROLES.items():
            r = (
                await db.execute(
                    select(Role).where(Role.name == role_name, Role.organization_id.is_(None))
                )
            ).scalar_one_or_none()
            if r is None:
                r = Role(
                    organization_id=None,
                    name=role_name,
                    description=cfg["description"],
                    is_system=True,
                )
                db.add(r)
                await db.flush()
                for pkey in cfg["permissions"]:
                    db.add(RolePermission(role_id=r.id, permission_id=perm_map[pkey].id))
            role_map[role_name] = r

        # 3. Seed demo organization
        org = (
            await db.execute(select(Organization).where(Organization.slug == "sentinelx-soc"))
        ).scalar_one_or_none()
        if org is None:
            org = Organization(
                name="SentinelX Demo SOC",
                slug="sentinelx-soc",
                description="Primary defensive security operations organization",
                retention_days=90,
            )
            db.add(org)
            await db.flush()

        # 4. Seed demo users (Owner & Analyst)
        demo_users = [
            ("owner@sentinelx.example.com", "Alex Mercer", "SentinelX!2026", "Organization Owner"),
            ("analyst@sentinelx.example.com", "Maya Lin", "SentinelX!2026", "Security Analyst"),
        ]
        for email, full_name, pwd, role_name in demo_users:
            u = (await db.execute(select(User).where(User.email == email))).scalar_one_or_none()
            if u is None:
                u = User(
                    email=email,
                    full_name=full_name,
                    password_hash=hash_password(pwd),
                    is_active=True,
                    is_verified=True,
                )
                db.add(u)
                await db.flush()
                mem = OrganizationMembership(
                    organization_id=org.id,
                    user_id=u.id,
                    status="ACTIVE",
                    is_default=True,
                )
                db.add(mem)
                await db.flush()
                db.add(MembershipRole(membership_id=mem.id, role_id=role_map[role_name].id))

        # 5. Seed demo assets & source
        for hostname, ip, atype, crit in [
            ("prod-auth-01", "198.51.100.10", "server", "critical"),
            ("prod-db-01", "198.51.100.20", "database", "critical"),
            ("eng-ws-042", "192.0.2.42", "workstation", "medium"),
        ]:
            existing_asset = (
                await db.execute(
                    select(Asset).where(Asset.organization_id == org.id, Asset.hostname == hostname)
                )
            ).scalar_one_or_none()
            if existing_asset is None:
                db.add(
                    Asset(
                        organization_id=org.id,
                        hostname=hostname,
                        ip_address=ip,
                        asset_type=atype,
                        operating_system="Ubuntu 24.04 LTS",
                        environment="production",
                        criticality=crit,
                        status="ACTIVE",
                    )
                )

        existing_src = (
            await db.execute(
                select(IngestionSource).where(
                    IngestionSource.organization_id == org.id,
                    IngestionSource.name == "linux-auth-fixture",
                )
            )
        ).scalar_one_or_none()
        if existing_src is None:
            db.add(
                IngestionSource(
                    organization_id=org.id,
                    name="linux-auth-fixture",
                    source_type="generic_json",
                    description="Synthetic SSH/Linux auth fixture source",
                )
            )

        # 6. Seed detection rules
        existing_rule = (
            await db.execute(
                select(DetectionRule).where(
                    DetectionRule.organization_id == org.id,
                    DetectionRule.name == "Repeated authentication failures",
                )
            )
        ).scalar_one_or_none()
        if existing_rule is None:
            db.add(
                DetectionRule(
                    organization_id=org.id,
                    name="Repeated authentication failures",
                    description="Detect repeated failed authentication events from a single source IP.",
                    severity="high",
                    status="ENABLED",
                    enabled=True,
                    cooldown_seconds=300,
                    conditions={
                        "event_type": "authentication.failure",
                        "group_by": ["source_ip", "actor"],
                        "threshold": 5,
                        "window_seconds": 300,
                    },
                )
            )
            db.add(
                DetectionRule(
                    organization_id=org.id,
                    name="Privilege escalation grant",
                    description="Alert on unexpected sudo or privilege role changes.",
                    severity="high",
                    status="ENABLED",
                    enabled=True,
                    cooldown_seconds=120,
                    conditions={"event_type": "privilege.change"},
                )
            )

        # 7. Seed threat indicators
        existing_ioc = (
            await db.execute(
                select(ThreatIndicator).where(
                    ThreatIndicator.organization_id == org.id,
                    ThreatIndicator.value == "192.0.2.99",
                )
            )
        ).scalar_one_or_none()
        if existing_ioc is None:
            db.add(
                ThreatIndicator(
                    organization_id=org.id,
                    indicator_type="ip",
                    value="192.0.2.99",
                    source_name="fixture-feed",
                    confidence=85,
                    status="SUSPICIOUS",
                    notes="Documentation-range IP used for brute-force fixture testing.",
                )
            )

        await db.commit()

        # 8. Seed initial synthetic events
        ev_service = EventService(db)
        baseline_events = [
            RawEventInput(**ev)
            for ev in generate_synthetic_events(
                scenario="mixed_baseline", count=20, seed=42, asset_hostname="prod-auth-01"
            )
        ]
        await ev_service.ingest_batch(
            organization_id=org.id,
            default_source="linux-auth-fixture",
            source_id=None,
            raw_events=baseline_events,
        )
        bf_events = [
            RawEventInput(**ev)
            for ev in generate_synthetic_events(
                scenario="brute_force_ssh", count=6, seed=99, asset_hostname="prod-auth-01"
            )
        ]
        await ev_service.ingest_batch(
            organization_id=org.id,
            default_source="linux-auth-fixture",
            source_id=None,
            raw_events=bf_events,
        )


if __name__ == "__main__":
    asyncio.run(seed_database())
