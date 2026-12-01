import uuid
from datetime import datetime

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.dependencies import (
    AuthContext,
    SourceAuthContext,
    get_source_context,
    require_permission,
)
from app.core.rate_limit import check_rate_limit
from app.core.session import get_db
from app.modules.audit.service import write_audit_log
from app.modules.detection.models import EventMatch
from app.modules.events.fixture_generator import generate_synthetic_events
from app.modules.events.schemas import (
    IngestBatchRequest,
    IngestBatchResponse,
    PaginatedEventsResponse,
    RawEventInput,
    ReplayRequest,
    SecurityEventOut,
)
from app.modules.events.service import EventService

router = APIRouter(prefix="/events", tags=["Events"])


@router.post("/ingest", response_model=IngestBatchResponse, status_code=202)
async def ingest_events(
    body: IngestBatchRequest,
    source_ctx: SourceAuthContext = Depends(get_source_context),
    db: AsyncSession = Depends(get_db),
) -> IngestBatchResponse:
    await check_rate_limit(f"ingest:{source_ctx.source.id}", limit=120, window_seconds=60)
    service = EventService(db)
    return await service.ingest_batch(
        organization_id=source_ctx.organization_id,
        default_source=source_ctx.source.name,
        source_id=source_ctx.source.id,
        raw_events=body.events,
    )


@router.post("/replay", response_model=IngestBatchResponse, status_code=202)
async def replay_fixture_events(
    body: ReplayRequest,
    ctx: AuthContext = Depends(require_permission("events.ingest")),
    db: AsyncSession = Depends(get_db),
) -> IngestBatchResponse:
    synthetic = generate_synthetic_events(
        scenario=body.scenario,
        count=body.count,
        seed=body.seed,
        asset_hostname=body.asset_hostname,
    )
    raw_inputs = [RawEventInput(**ev) for ev in synthetic]
    service = EventService(db)
    res = await service.ingest_batch(
        organization_id=ctx.organization.id,
        default_source="fixture-replay",
        source_id=None,
        raw_events=raw_inputs,
    )
    await write_audit_log(
        db,
        organization_id=ctx.organization.id,
        actor_user_id=ctx.user.id,
        actor_email=ctx.user.email,
        action="events.replayed",
        resource_type="security_event",
        request_id=ctx.request_id,
        ip_address=ctx.ip_address,
        metadata={"scenario": body.scenario, "count": body.count, "accepted": res.accepted},
    )
    await db.commit()
    return res


@router.get("", response_model=PaginatedEventsResponse)
async def search_events(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=100),
    search: str | None = Query(default=None),
    severity: str | None = Query(default=None),
    category: str | None = Query(default=None),
    event_type: str | None = Query(default=None),
    asset_id: uuid.UUID | None = Query(default=None),
    source_ip: str | None = Query(default=None),
    actor: str | None = Query(default=None),
    start_time: datetime | None = Query(default=None),
    end_time: datetime | None = Query(default=None),
    ctx: AuthContext = Depends(require_permission("events.read")),
    db: AsyncSession = Depends(get_db),
) -> PaginatedEventsResponse:
    service = EventService(db)
    return await service.search_events(
        organization_id=ctx.organization.id,
        page=page,
        page_size=page_size,
        search=search,
        severity=severity,
        category=category,
        event_type=event_type,
        asset_id=asset_id,
        source_ip=source_ip,
        actor=actor,
        start_time=start_time,
        end_time=end_time,
    )


@router.get("/{event_id}", response_model=SecurityEventOut)
async def get_event(
    event_id: uuid.UUID,
    ctx: AuthContext = Depends(require_permission("events.read")),
    db: AsyncSession = Depends(get_db),
) -> SecurityEventOut:
    service = EventService(db)
    ev = await service.get_event_detail(ctx.organization.id, event_id)
    return SecurityEventOut(
        id=ev.id,
        organization_id=ev.organization_id,
        asset_id=ev.asset_id,
        source=ev.source,
        source_event_id=ev.source_event_id,
        event_type=ev.event_type,
        event_category=ev.event_category,
        severity=ev.severity,
        occurred_at=ev.occurred_at,
        received_at=ev.received_at,
        actor=ev.actor,
        source_ip=ev.source_ip,
        destination_ip=ev.destination_ip,
        payload=ev.payload,
        normalizer_version=ev.normalizer_version,
    )


@router.get("/{event_id}/matches")
async def get_event_matches(
    event_id: uuid.UUID,
    ctx: AuthContext = Depends(require_permission("events.read")),
    db: AsyncSession = Depends(get_db),
) -> list[dict]:
    service = EventService(db)
    await service.get_event_detail(ctx.organization.id, event_id)
    stmt = select(EventMatch).where(
        EventMatch.organization_id == ctx.organization.id,
        EventMatch.event_id == event_id,
    )
    matches = (await db.execute(stmt)).scalars().all()
    return [
        {
            "id": str(m.id),
            "rule_id": str(m.rule_id),
            "rule_version": m.rule_version,
            "severity": m.severity,
            "evidence": m.evidence,
            "matched_at": m.matched_at.isoformat(),
        }
        for m in matches
    ]
