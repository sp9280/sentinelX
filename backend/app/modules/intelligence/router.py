import uuid
from datetime import datetime

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.dependencies import AuthContext, require_permission
from app.core.exceptions import ConflictError, NotFoundError, ValidationError
from app.core.session import get_db
from app.modules.audit.service import write_audit_log
from app.modules.intelligence.models import IndicatorMatch, ThreatIndicator
from app.modules.intelligence.service import normalize_and_validate_ioc

router = APIRouter(prefix="/intelligence", tags=["Threat Intelligence"])


class IndicatorCreate(BaseModel):
    indicator_type: str = Field(pattern="^(ip|domain|url|hash)$")
    value: str = Field(min_length=2, max_length=512)
    source_name: str = Field(default="manual", max_length=120)
    confidence: int = Field(default=75, ge=0, le=100)
    status: str = Field(default="SUSPICIOUS", pattern="^(TRUSTED|SUSPICIOUS|CONFIRMED|EXPIRED)$")
    expires_at: datetime | None = None
    notes: str | None = None


class IndicatorUpdate(BaseModel):
    status: str | None = Field(default=None, pattern="^(TRUSTED|SUSPICIOUS|CONFIRMED|EXPIRED)$")
    confidence: int | None = Field(default=None, ge=0, le=100)
    expires_at: datetime | None = None
    notes: str | None = None


class IndicatorImportRequest(BaseModel):
    source_name: str = Field(min_length=2, max_length=120)
    indicators: list[IndicatorCreate] = Field(min_length=1, max_length=200)


class IndicatorOut(BaseModel):
    id: uuid.UUID
    indicator_type: str
    value: str
    source_name: str
    confidence: int
    status: str
    first_seen_at: datetime
    last_seen_at: datetime
    expires_at: datetime | None
    notes: str | None


@router.get("/indicators", response_model=list[IndicatorOut])
async def list_indicators(
    indicator_type: str | None = Query(default=None),
    status: str | None = Query(default=None),
    ctx: AuthContext = Depends(require_permission("intelligence.read")),
    db: AsyncSession = Depends(get_db),
) -> list[IndicatorOut]:
    stmt = select(ThreatIndicator).where(ThreatIndicator.organization_id == ctx.organization.id)
    if indicator_type:
        stmt = stmt.where(ThreatIndicator.indicator_type == indicator_type.lower())
    if status:
        stmt = stmt.where(ThreatIndicator.status == status.upper())
    stmt = stmt.order_by(ThreatIndicator.last_seen_at.desc())
    rows = (await db.execute(stmt)).scalars().all()
    return [
        IndicatorOut(
            id=r.id,
            indicator_type=r.indicator_type,
            value=r.value,
            source_name=r.source_name,
            confidence=r.confidence,
            status=r.status,
            first_seen_at=r.first_seen_at,
            last_seen_at=r.last_seen_at,
            expires_at=r.expires_at,
            notes=r.notes,
        )
        for r in rows
    ]


@router.post("/indicators", response_model=IndicatorOut, status_code=201)
async def create_indicator(
    body: IndicatorCreate,
    ctx: AuthContext = Depends(require_permission("intelligence.manage")),
    db: AsyncSession = Depends(get_db),
) -> IndicatorOut:
    norm_val = normalize_and_validate_ioc(body.indicator_type, body.value)
    existing = (
        await db.execute(
            select(ThreatIndicator).where(
                ThreatIndicator.organization_id == ctx.organization.id,
                ThreatIndicator.indicator_type == body.indicator_type,
                ThreatIndicator.value == norm_val,
            )
        )
    ).scalar_one_or_none()
    if existing is not None:
        raise ConflictError("Indicator already exists in this organization.")

    ind = ThreatIndicator(
        organization_id=ctx.organization.id,
        indicator_type=body.indicator_type,
        value=norm_val,
        source_name=body.source_name,
        confidence=body.confidence,
        status=body.status,
        expires_at=body.expires_at,
        notes=body.notes,
    )
    db.add(ind)
    await db.flush()
    await write_audit_log(
        db,
        organization_id=ctx.organization.id,
        actor_user_id=ctx.user.id,
        actor_email=ctx.user.email,
        action="intelligence.indicator_created",
        resource_type="threat_indicator",
        resource_id=str(ind.id),
        request_id=ctx.request_id,
        ip_address=ctx.ip_address,
        metadata={"type": ind.indicator_type, "value": ind.value},
    )
    await db.commit()
    return IndicatorOut(
        id=ind.id,
        indicator_type=ind.indicator_type,
        value=ind.value,
        source_name=ind.source_name,
        confidence=ind.confidence,
        status=ind.status,
        first_seen_at=ind.first_seen_at,
        last_seen_at=ind.last_seen_at,
        expires_at=ind.expires_at,
        notes=ind.notes,
    )


@router.patch("/indicators/{indicator_id}", response_model=IndicatorOut)
async def update_indicator(
    indicator_id: uuid.UUID,
    body: IndicatorUpdate,
    ctx: AuthContext = Depends(require_permission("intelligence.manage")),
    db: AsyncSession = Depends(get_db),
) -> IndicatorOut:
    ind = (
        await db.execute(
            select(ThreatIndicator).where(
                ThreatIndicator.id == indicator_id,
                ThreatIndicator.organization_id == ctx.organization.id,
            )
        )
    ).scalar_one_or_none()
    if ind is None:
        raise NotFoundError("Indicator not found.")
    if body.status is not None:
        ind.status = body.status
    if body.confidence is not None:
        ind.confidence = body.confidence
    if body.expires_at is not None:
        ind.expires_at = body.expires_at
    if body.notes is not None:
        ind.notes = body.notes

    await write_audit_log(
        db,
        organization_id=ctx.organization.id,
        actor_user_id=ctx.user.id,
        actor_email=ctx.user.email,
        action="intelligence.indicator_updated",
        resource_type="threat_indicator",
        resource_id=str(ind.id),
        request_id=ctx.request_id,
        ip_address=ctx.ip_address,
        metadata=body.model_dump(exclude_none=True, mode="json"),
    )
    await db.commit()
    return IndicatorOut(
        id=ind.id,
        indicator_type=ind.indicator_type,
        value=ind.value,
        source_name=ind.source_name,
        confidence=ind.confidence,
        status=ind.status,
        first_seen_at=ind.first_seen_at,
        last_seen_at=ind.last_seen_at,
        expires_at=ind.expires_at,
        notes=ind.notes,
    )


@router.post("/import")
async def import_indicators(
    body: IndicatorImportRequest,
    ctx: AuthContext = Depends(require_permission("intelligence.manage")),
    db: AsyncSession = Depends(get_db),
) -> dict:
    created = 0
    skipped = 0
    for item in body.indicators:
        try:
            norm_val = normalize_and_validate_ioc(item.indicator_type, item.value)
        except ValidationError:
            skipped += 1
            continue
        existing = (
            await db.execute(
                select(ThreatIndicator).where(
                    ThreatIndicator.organization_id == ctx.organization.id,
                    ThreatIndicator.indicator_type == item.indicator_type,
                    ThreatIndicator.value == norm_val,
                )
            )
        ).scalar_one_or_none()
        if existing is not None:
            skipped += 1
            continue
        db.add(
            ThreatIndicator(
                organization_id=ctx.organization.id,
                indicator_type=item.indicator_type,
                value=norm_val,
                source_name=body.source_name,
                confidence=item.confidence,
                status=item.status,
                expires_at=item.expires_at,
                notes=item.notes,
            )
        )
        created += 1

    await write_audit_log(
        db,
        organization_id=ctx.organization.id,
        actor_user_id=ctx.user.id,
        actor_email=ctx.user.email,
        action="intelligence.feed_imported",
        resource_type="threat_indicator",
        request_id=ctx.request_id,
        ip_address=ctx.ip_address,
        metadata={"source": body.source_name, "created": created, "skipped": skipped},
    )
    await db.commit()
    return {"created": created, "skipped": skipped}


@router.get("/matches")
async def list_indicator_matches(
    ctx: AuthContext = Depends(require_permission("intelligence.read")),
    db: AsyncSession = Depends(get_db),
) -> list[dict]:
    stmt = (
        select(IndicatorMatch)
        .where(IndicatorMatch.organization_id == ctx.organization.id)
        .order_by(IndicatorMatch.matched_at.desc())
        .limit(100)
    )
    matches = (await db.execute(stmt)).scalars().all()
    return [
        {
            "id": str(m.id),
            "indicator_id": str(m.indicator_id),
            "event_id": str(m.event_id),
            "matched_field": m.matched_field,
            "matched_value": m.matched_value,
            "matched_at": m.matched_at.isoformat(),
        }
        for m in matches
    ]
