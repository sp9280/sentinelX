import math
import uuid
from datetime import datetime

from prometheus_client import Counter
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import utc_now
from app.core.exceptions import NotFoundError
from app.core.redis_client import publish_org_event
from app.modules.assets.models import Asset
from app.modules.events.models import (
    EventDeduplicationKey,
    EventOutbox,
    EventProcessingStatus,
    SecurityEvent,
)
from app.modules.events.normalizers.generic_json import normalize_generic_json
from app.modules.events.schemas import (
    IngestBatchResponse,
    PaginatedEventsResponse,
    RawEventInput,
    SecurityEventOut,
)

EVENTS_INGESTED_TOTAL = Counter(
    "sentinelx_events_ingested_total",
    "Total security events ingested",
    ["severity"],
)


class EventService:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def ingest_batch(
        self,
        *,
        organization_id: uuid.UUID,
        default_source: str,
        source_id: uuid.UUID | None,
        raw_events: list[RawEventInput],
    ) -> IngestBatchResponse:
        accepted_events: list[SecurityEvent] = []
        duplicates = 0

        for raw in raw_events:
            raw_dict = raw.model_dump()
            norm = normalize_generic_json(raw_dict, default_source=default_source)

            # Deduplication check when source_event_id is provided
            dedup_key = (
                f"{norm['source']}:{norm['source_event_id']}" if norm["source_event_id"] else None
            )
            if dedup_key:
                existing_dedup = (
                    await self.db.execute(
                        select(EventDeduplicationKey).where(
                            EventDeduplicationKey.organization_id == organization_id,
                            EventDeduplicationKey.dedup_key == dedup_key,
                        )
                    )
                ).scalar_one_or_none()
                if existing_dedup is not None:
                    duplicates += 1
                    continue

            # Resolve asset ownership safely within organization
            asset_id: uuid.UUID | None = None
            if raw.asset_id is not None:
                asset = (
                    await self.db.execute(
                        select(Asset).where(
                            Asset.id == raw.asset_id,
                            Asset.organization_id == organization_id,
                        )
                    )
                ).scalar_one_or_none()
                if asset is not None:
                    asset_id = asset.id
                    asset.last_seen_at = utc_now()
                    if asset.status == "REGISTERED":
                        asset.status = "ACTIVE"
            elif norm.get("asset_hostname"):
                asset = (
                    await self.db.execute(
                        select(Asset).where(
                            Asset.hostname == norm["asset_hostname"],
                            Asset.organization_id == organization_id,
                        )
                    )
                ).scalar_one_or_none()
                if asset is not None:
                    asset_id = asset.id
                    asset.last_seen_at = utc_now()
                    if asset.status == "REGISTERED":
                        asset.status = "ACTIVE"

            event = SecurityEvent(
                organization_id=organization_id,
                asset_id=asset_id,
                source_id=source_id,
                source=norm["source"],
                source_event_id=norm["source_event_id"],
                event_type=norm["event_type"],
                event_category=norm["event_category"],
                severity=norm["severity"],
                occurred_at=norm["occurred_at"],
                actor=norm["actor"],
                source_ip=norm["source_ip"],
                destination_ip=norm["destination_ip"],
                payload=norm["payload"],
                raw_event=norm["raw_event"],
                normalizer_version=norm["normalizer_version"],
            )
            self.db.add(event)
            await self.db.flush()

            if dedup_key:
                self.db.add(
                    EventDeduplicationKey(
                        organization_id=organization_id,
                        dedup_key=dedup_key,
                        event_id=event.id,
                    )
                )

            self.db.add(
                EventProcessingStatus(
                    organization_id=organization_id,
                    event_id=event.id,
                    status="PROCESSED",
                    attempts=1,
                )
            )
            self.db.add(
                EventOutbox(
                    organization_id=organization_id,
                    aggregate_type="security_event",
                    aggregate_id=event.id,
                    event_name="event.ingested",
                    payload={"event_id": str(event.id), "event_type": event.event_type},
                    status="PUBLISHED",
                    published_at=utc_now(),
                )
            )
            accepted_events.append(event)
            EVENTS_INGESTED_TOTAL.labels(severity=event.severity).inc()

        await self.db.commit()

        # Run downstream detection, IOC matching, and behavior analytics
        if accepted_events:
            from app.modules.behavior.service import BehaviorService
            from app.modules.detection.service import DetectionService
            from app.modules.intelligence.service import IntelligenceService

            det_service = DetectionService(self.db)
            intel_service = IntelligenceService(self.db)
            beh_service = BehaviorService(self.db)

            for ev in accepted_events:
                await det_service.evaluate_event(ev)
                await intel_service.match_event(ev)
                await beh_service.evaluate_event(ev)

            await self.db.commit()

            for ev in accepted_events[-10:]:
                await publish_org_event(
                    str(organization_id),
                    "events",
                    {
                        "id": str(uuid.uuid4()),
                        "type": "event.ingested",
                        "version": 1,
                        "occurred_at": ev.occurred_at.isoformat(),
                        "data": {
                            "event_id": str(ev.id),
                            "event_type": ev.event_type,
                            "severity": ev.severity,
                            "source": ev.source,
                        },
                    },
                )

        return IngestBatchResponse(
            accepted=len(accepted_events),
            duplicates=duplicates,
            rejected=0,
            event_ids=[e.id for e in accepted_events],
        )

    async def search_events(
        self,
        *,
        organization_id: uuid.UUID,
        page: int = 1,
        page_size: int = 25,
        search: str | None = None,
        severity: str | None = None,
        category: str | None = None,
        event_type: str | None = None,
        asset_id: uuid.UUID | None = None,
        source_ip: str | None = None,
        actor: str | None = None,
        start_time: datetime | None = None,
        end_time: datetime | None = None,
    ) -> PaginatedEventsResponse:
        filters = [SecurityEvent.organization_id == organization_id]
        if search:
            like = f"%{search.strip()}%"
            filters.append(
                (SecurityEvent.event_type.ilike(like))
                | (SecurityEvent.source.ilike(like))
                | (SecurityEvent.actor.ilike(like))
                | (SecurityEvent.source_ip.ilike(like))
            )
        if severity:
            filters.append(SecurityEvent.severity == severity.lower())
        if category:
            filters.append(SecurityEvent.event_category == category.lower())
        if event_type:
            filters.append(SecurityEvent.event_type == event_type)
        if asset_id:
            filters.append(SecurityEvent.asset_id == asset_id)
        if source_ip:
            filters.append(SecurityEvent.source_ip == source_ip)
        if actor:
            filters.append(SecurityEvent.actor.ilike(f"%{actor}%"))
        if start_time:
            filters.append(SecurityEvent.occurred_at >= start_time)
        if end_time:
            filters.append(SecurityEvent.occurred_at <= end_time)

        total = (
            await self.db.execute(select(func.count(SecurityEvent.id)).where(*filters))
        ).scalar() or 0
        total_pages = max(1, math.ceil(total / page_size))

        stmt = (
            select(SecurityEvent)
            .where(*filters)
            .order_by(SecurityEvent.occurred_at.desc(), SecurityEvent.id.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        rows = (await self.db.execute(stmt)).scalars().all()
        items = [
            SecurityEventOut(
                id=e.id,
                organization_id=e.organization_id,
                asset_id=e.asset_id,
                source=e.source,
                source_event_id=e.source_event_id,
                event_type=e.event_type,
                event_category=e.event_category,
                severity=e.severity,
                occurred_at=e.occurred_at,
                received_at=e.received_at,
                actor=e.actor,
                source_ip=e.source_ip,
                destination_ip=e.destination_ip,
                payload=e.payload,
                normalizer_version=e.normalizer_version,
            )
            for e in rows
        ]
        return PaginatedEventsResponse(
            items=items,
            total=total,
            page=page,
            page_size=page_size,
            total_pages=total_pages,
        )

    async def get_event_detail(
        self, organization_id: uuid.UUID, event_id: uuid.UUID
    ) -> SecurityEvent:
        ev = (
            await self.db.execute(
                select(SecurityEvent).where(
                    SecurityEvent.id == event_id,
                    SecurityEvent.organization_id == organization_id,
                )
            )
        ).scalar_one_or_none()
        if ev is None:
            raise NotFoundError("Security event not found.")
        return ev
