import csv
import io
import uuid
from datetime import datetime

from fastapi import APIRouter, Depends, File, Query, UploadFile
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.dependencies import AuthContext, require_permission
from app.core.exceptions import ConflictError, NotFoundError, ValidationError
from app.core.security import generate_secure_token, hash_token
from app.core.session import get_db
from app.modules.assets.models import (
    Asset,
    AssetTag,
    AssetTagLink,
    IngestionSource,
    SourceCredential,
)
from app.modules.audit.service import write_audit_log
from app.modules.events.models import SecurityEvent
from app.modules.incidents.models import Incident, IncidentEvent

router = APIRouter(prefix="/assets", tags=["Assets"])

ALLOWED_ASSET_STATUSES = {"REGISTERED", "ACTIVE", "STALE", "INACTIVE"}


class AssetCreate(BaseModel):
    hostname: str = Field(min_length=1, max_length=255)
    asset_type: str = Field(default="server", max_length=50)
    ip_address: str | None = Field(default=None, max_length=64)
    operating_system: str | None = Field(default=None, max_length=120)
    environment: str = Field(default="production", max_length=50)
    owner: str | None = Field(default=None, max_length=150)
    criticality: str = Field(default="medium", pattern="^(low|medium|high|critical)$")
    tags: list[str] = Field(default_factory=list)
    notes: str | None = None


class AssetUpdate(BaseModel):
    asset_type: str | None = Field(default=None, max_length=50)
    ip_address: str | None = Field(default=None, max_length=64)
    operating_system: str | None = Field(default=None, max_length=120)
    environment: str | None = Field(default=None, max_length=50)
    owner: str | None = Field(default=None, max_length=150)
    criticality: str | None = Field(default=None, pattern="^(low|medium|high|critical)$")
    status: str | None = None
    tags: list[str] | None = None
    notes: str | None = None


class AssetOut(BaseModel):
    id: uuid.UUID
    hostname: str
    asset_type: str
    ip_address: str | None
    operating_system: str | None
    environment: str
    owner: str | None
    criticality: str
    status: str
    last_seen_at: datetime | None
    notes: str | None
    tags: list[str]
    event_count: int = 0
    created_at: datetime


class SourceCreate(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    source_type: str = Field(default="generic_json", max_length=50)
    description: str | None = None


class SourceOut(BaseModel):
    id: uuid.UUID
    name: str
    source_type: str
    is_active: bool
    description: str | None
    created_at: datetime
    raw_source_key: str | None = None


async def _sync_asset_tags(
    db: AsyncSession, org_id: uuid.UUID, asset_id: uuid.UUID, tag_names: list[str]
) -> list[str]:
    clean = sorted({t.strip().lower() for t in tag_names if t.strip()})
    result_tags: list[str] = []
    for name in clean:
        tag = (
            await db.execute(
                select(AssetTag).where(AssetTag.organization_id == org_id, AssetTag.name == name)
            )
        ).scalar_one_or_none()
        if tag is None:
            tag = AssetTag(organization_id=org_id, name=name)
            db.add(tag)
            await db.flush()
        link = (
            await db.execute(
                select(AssetTagLink).where(
                    AssetTagLink.asset_id == asset_id, AssetTagLink.tag_id == tag.id
                )
            )
        ).scalar_one_or_none()
        if link is None:
            db.add(AssetTagLink(asset_id=asset_id, tag_id=tag.id))
        result_tags.append(name)
    return result_tags


async def _get_asset_tags(db: AsyncSession, asset_id: uuid.UUID) -> list[str]:
    stmt = (
        select(AssetTag.name)
        .join(AssetTagLink, AssetTagLink.tag_id == AssetTag.id)
        .where(AssetTagLink.asset_id == asset_id)
        .order_by(AssetTag.name)
    )
    return list((await db.execute(stmt)).scalars().all())


@router.get("", response_model=list[AssetOut])
async def list_assets(
    search: str | None = Query(default=None),
    status: str | None = Query(default=None),
    environment: str | None = Query(default=None),
    ctx: AuthContext = Depends(require_permission("assets.read")),
    db: AsyncSession = Depends(get_db),
) -> list[AssetOut]:
    stmt = select(Asset).where(Asset.organization_id == ctx.organization.id)
    if search:
        like = f"%{search.strip()}%"
        stmt = stmt.where((Asset.hostname.ilike(like)) | (Asset.ip_address.ilike(like)))
    if status:
        stmt = stmt.where(Asset.status == status.upper())
    if environment:
        stmt = stmt.where(Asset.environment == environment)
    stmt = stmt.order_by(Asset.created_at.desc())
    assets = (await db.execute(stmt)).scalars().all()

    out: list[AssetOut] = []
    for a in assets:
        tags = await _get_asset_tags(db, a.id)
        ev_count = (
            await db.execute(
                select(func.count(SecurityEvent.id)).where(
                    SecurityEvent.organization_id == ctx.organization.id,
                    SecurityEvent.asset_id == a.id,
                )
            )
        ).scalar() or 0
        out.append(
            AssetOut(
                id=a.id,
                hostname=a.hostname,
                asset_type=a.asset_type,
                ip_address=a.ip_address,
                operating_system=a.operating_system,
                environment=a.environment,
                owner=a.owner,
                criticality=a.criticality,
                status=a.status,
                last_seen_at=a.last_seen_at,
                notes=a.notes,
                tags=tags,
                event_count=ev_count,
                created_at=a.created_at,
            )
        )
    return out


@router.post("", response_model=AssetOut, status_code=201)
async def create_asset(
    body: AssetCreate,
    ctx: AuthContext = Depends(require_permission("assets.manage")),
    db: AsyncSession = Depends(get_db),
) -> AssetOut:
    existing = (
        await db.execute(
            select(Asset).where(
                Asset.organization_id == ctx.organization.id,
                Asset.hostname == body.hostname.strip(),
            )
        )
    ).scalar_one_or_none()
    if existing is not None:
        raise ConflictError(f"Asset with hostname '{body.hostname}' already exists.")

    asset = Asset(
        organization_id=ctx.organization.id,
        hostname=body.hostname.strip(),
        asset_type=body.asset_type,
        ip_address=body.ip_address,
        operating_system=body.operating_system,
        environment=body.environment,
        owner=body.owner,
        criticality=body.criticality,
        status="REGISTERED",
        notes=body.notes,
    )
    db.add(asset)
    await db.flush()
    tags = await _sync_asset_tags(db, ctx.organization.id, asset.id, body.tags)
    await write_audit_log(
        db,
        organization_id=ctx.organization.id,
        actor_user_id=ctx.user.id,
        actor_email=ctx.user.email,
        action="asset.created",
        resource_type="asset",
        resource_id=str(asset.id),
        request_id=ctx.request_id,
        ip_address=ctx.ip_address,
        metadata={"hostname": asset.hostname},
    )
    await db.commit()
    return AssetOut(
        id=asset.id,
        hostname=asset.hostname,
        asset_type=asset.asset_type,
        ip_address=asset.ip_address,
        operating_system=asset.operating_system,
        environment=asset.environment,
        owner=asset.owner,
        criticality=asset.criticality,
        status=asset.status,
        last_seen_at=asset.last_seen_at,
        notes=asset.notes,
        tags=tags,
        event_count=0,
        created_at=asset.created_at,
    )


@router.get("/sources", response_model=list[SourceOut])
async def list_ingestion_sources(
    ctx: AuthContext = Depends(require_permission("assets.read")),
    db: AsyncSession = Depends(get_db),
) -> list[SourceOut]:
    stmt = (
        select(IngestionSource)
        .where(IngestionSource.organization_id == ctx.organization.id)
        .order_by(IngestionSource.created_at.desc())
    )
    sources = (await db.execute(stmt)).scalars().all()
    return [
        SourceOut(
            id=s.id,
            name=s.name,
            source_type=s.source_type,
            is_active=s.is_active,
            description=s.description,
            created_at=s.created_at,
        )
        for s in sources
    ]


@router.post("/sources", response_model=SourceOut, status_code=201)
async def create_ingestion_source(
    body: SourceCreate,
    ctx: AuthContext = Depends(require_permission("assets.manage")),
    db: AsyncSession = Depends(get_db),
) -> SourceOut:
    existing = (
        await db.execute(
            select(IngestionSource).where(
                IngestionSource.organization_id == ctx.organization.id,
                IngestionSource.name == body.name.strip(),
            )
        )
    ).scalar_one_or_none()
    if existing is not None:
        raise ConflictError(f"Ingestion source '{body.name}' already exists.")

    source = IngestionSource(
        organization_id=ctx.organization.id,
        name=body.name.strip(),
        source_type=body.source_type,
        description=body.description,
    )
    db.add(source)
    await db.flush()

    raw_key = f"sxsrc_{generate_secure_token(32)}"
    cred = SourceCredential(
        organization_id=ctx.organization.id,
        source_id=source.id,
        key_prefix=raw_key[:12],
        key_hash=hash_token(raw_key),
    )
    db.add(cred)
    await write_audit_log(
        db,
        organization_id=ctx.organization.id,
        actor_user_id=ctx.user.id,
        actor_email=ctx.user.email,
        action="ingestion_source.created",
        resource_type="ingestion_source",
        resource_id=str(source.id),
        request_id=ctx.request_id,
        ip_address=ctx.ip_address,
        metadata={"name": source.name},
    )
    await db.commit()
    return SourceOut(
        id=source.id,
        name=source.name,
        source_type=source.source_type,
        is_active=source.is_active,
        description=source.description,
        created_at=source.created_at,
        raw_source_key=raw_key,
    )


@router.get("/{asset_id}", response_model=AssetOut)
async def get_asset(
    asset_id: uuid.UUID,
    ctx: AuthContext = Depends(require_permission("assets.read")),
    db: AsyncSession = Depends(get_db),
) -> AssetOut:
    asset = (
        await db.execute(
            select(Asset).where(Asset.id == asset_id, Asset.organization_id == ctx.organization.id)
        )
    ).scalar_one_or_none()
    if asset is None:
        raise NotFoundError("Asset not found.")
    tags = await _get_asset_tags(db, asset.id)
    ev_count = (
        await db.execute(
            select(func.count(SecurityEvent.id)).where(
                SecurityEvent.organization_id == ctx.organization.id,
                SecurityEvent.asset_id == asset.id,
            )
        )
    ).scalar() or 0
    return AssetOut(
        id=asset.id,
        hostname=asset.hostname,
        asset_type=asset.asset_type,
        ip_address=asset.ip_address,
        operating_system=asset.operating_system,
        environment=asset.environment,
        owner=asset.owner,
        criticality=asset.criticality,
        status=asset.status,
        last_seen_at=asset.last_seen_at,
        notes=asset.notes,
        tags=tags,
        event_count=ev_count,
        created_at=asset.created_at,
    )


@router.patch("/{asset_id}", response_model=AssetOut)
async def update_asset(
    asset_id: uuid.UUID,
    body: AssetUpdate,
    ctx: AuthContext = Depends(require_permission("assets.manage")),
    db: AsyncSession = Depends(get_db),
) -> AssetOut:
    asset = (
        await db.execute(
            select(Asset).where(Asset.id == asset_id, Asset.organization_id == ctx.organization.id)
        )
    ).scalar_one_or_none()
    if asset is None:
        raise NotFoundError("Asset not found.")

    if body.status is not None and body.status.upper() not in ALLOWED_ASSET_STATUSES:
        raise ValidationError(f"Invalid asset status: {body.status}")

    for field in [
        "asset_type",
        "ip_address",
        "operating_system",
        "environment",
        "owner",
        "criticality",
        "notes",
    ]:
        val = getattr(body, field)
        if val is not None:
            setattr(asset, field, val)
    if body.status is not None:
        asset.status = body.status.upper()

    tags = await _get_asset_tags(db, asset.id)
    if body.tags is not None:
        tags = await _sync_asset_tags(db, ctx.organization.id, asset.id, body.tags)

    await write_audit_log(
        db,
        organization_id=ctx.organization.id,
        actor_user_id=ctx.user.id,
        actor_email=ctx.user.email,
        action="asset.updated",
        resource_type="asset",
        resource_id=str(asset.id),
        request_id=ctx.request_id,
        ip_address=ctx.ip_address,
        metadata=body.model_dump(exclude_none=True),
    )
    await db.commit()
    return AssetOut(
        id=asset.id,
        hostname=asset.hostname,
        asset_type=asset.asset_type,
        ip_address=asset.ip_address,
        operating_system=asset.operating_system,
        environment=asset.environment,
        owner=asset.owner,
        criticality=asset.criticality,
        status=asset.status,
        last_seen_at=asset.last_seen_at,
        notes=asset.notes,
        tags=tags,
        event_count=0,
        created_at=asset.created_at,
    )


@router.post("/import")
async def import_assets_csv(
    file: UploadFile = File(...),
    ctx: AuthContext = Depends(require_permission("assets.manage")),
    db: AsyncSession = Depends(get_db),
) -> dict:
    raw = await file.read()
    if len(raw) > 1_000_000:
        raise ValidationError("CSV file exceeds 1MB limit.")
    text = raw.decode("utf-8", errors="replace")
    reader = csv.DictReader(io.StringIO(text))
    if not reader.fieldnames or "hostname" not in reader.fieldnames:
        raise ValidationError("CSV must contain a 'hostname' header column.")

    created = 0
    errors: list[dict] = []
    for idx, row in enumerate(reader, start=2):
        hostname = (row.get("hostname") or "").strip()
        if not hostname:
            errors.append({"row": idx, "error": "Missing hostname"})
            continue
        existing = (
            await db.execute(
                select(Asset).where(
                    Asset.organization_id == ctx.organization.id, Asset.hostname == hostname
                )
            )
        ).scalar_one_or_none()
        if existing is not None:
            errors.append({"row": idx, "error": f"Duplicate hostname '{hostname}'"})
            continue
        crit = (row.get("criticality") or "medium").strip().lower()
        if crit not in {"low", "medium", "high", "critical"}:
            crit = "medium"
        asset = Asset(
            organization_id=ctx.organization.id,
            hostname=hostname,
            asset_type=(row.get("asset_type") or "server").strip(),
            ip_address=(row.get("ip_address") or "").strip() or None,
            operating_system=(row.get("operating_system") or "").strip() or None,
            environment=(row.get("environment") or "production").strip(),
            owner=(row.get("owner") or "").strip() or None,
            criticality=crit,
        )
        db.add(asset)
        created += 1

    await write_audit_log(
        db,
        organization_id=ctx.organization.id,
        actor_user_id=ctx.user.id,
        actor_email=ctx.user.email,
        action="asset.csv_imported",
        resource_type="asset",
        request_id=ctx.request_id,
        ip_address=ctx.ip_address,
        metadata={"created": created, "error_count": len(errors)},
    )
    await db.commit()
    return {"created": created, "errors": errors}


@router.get("/{asset_id}/events")
async def get_asset_events(
    asset_id: uuid.UUID,
    limit: int = Query(default=50, ge=1, le=200),
    ctx: AuthContext = Depends(require_permission("events.read")),
    db: AsyncSession = Depends(get_db),
) -> list[dict]:
    asset = (
        await db.execute(
            select(Asset).where(Asset.id == asset_id, Asset.organization_id == ctx.organization.id)
        )
    ).scalar_one_or_none()
    if asset is None:
        raise NotFoundError("Asset not found.")
    stmt = (
        select(SecurityEvent)
        .where(
            SecurityEvent.organization_id == ctx.organization.id,
            SecurityEvent.asset_id == asset.id,
        )
        .order_by(SecurityEvent.occurred_at.desc())
        .limit(limit)
    )
    events = (await db.execute(stmt)).scalars().all()
    return [
        {
            "id": str(e.id),
            "event_type": e.event_type,
            "event_category": e.event_category,
            "severity": e.severity,
            "occurred_at": e.occurred_at.isoformat(),
            "actor": e.actor,
            "source_ip": e.source_ip,
        }
        for e in events
    ]


@router.get("/{asset_id}/incidents")
async def get_asset_incidents(
    asset_id: uuid.UUID,
    ctx: AuthContext = Depends(require_permission("incidents.read")),
    db: AsyncSession = Depends(get_db),
) -> list[dict]:
    asset = (
        await db.execute(
            select(Asset).where(Asset.id == asset_id, Asset.organization_id == ctx.organization.id)
        )
    ).scalar_one_or_none()
    if asset is None:
        raise NotFoundError("Asset not found.")
    stmt = (
        select(Incident)
        .join(IncidentEvent, IncidentEvent.incident_id == Incident.id)
        .join(SecurityEvent, SecurityEvent.id == IncidentEvent.event_id)
        .where(
            Incident.organization_id == ctx.organization.id,
            SecurityEvent.asset_id == asset.id,
        )
        .distinct()
        .order_by(Incident.created_at.desc())
    )
    incidents = (await db.execute(stmt)).scalars().all()
    return [
        {
            "id": str(i.id),
            "title": i.title,
            "status": i.status,
            "severity": i.severity,
            "created_at": i.created_at.isoformat(),
        }
        for i in incidents
    ]
