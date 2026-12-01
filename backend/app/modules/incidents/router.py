import uuid
from datetime import datetime

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.dependencies import AuthContext, require_permission
from app.core.exceptions import NotFoundError
from app.core.session import get_db
from app.modules.audit.service import write_audit_log
from app.modules.events.models import SecurityEvent
from app.modules.incidents.models import (
    Incident,
    IncidentEvent,
    IncidentNote,
    IncidentTimeline,
)
from app.modules.incidents.service import IncidentService

router = APIRouter(prefix="/incidents", tags=["Incidents"])


class IncidentCreate(BaseModel):
    title: str = Field(min_length=3, max_length=255)
    description: str | None = None
    severity: str = Field(default="medium", pattern="^(informational|low|medium|high|critical)$")
    priority: str = Field(default="P3", pattern="^(P1|P2|P3|P4)$")
    event_ids: list[uuid.UUID] = Field(default_factory=list)


class IncidentTransition(BaseModel):
    status: str
    reason: str | None = None


class IncidentAssign(BaseModel):
    assigned_to_user_id: uuid.UUID | None = None


class IncidentNoteCreate(BaseModel):
    content: str = Field(min_length=1, max_length=5000)


class IncidentLinkEvent(BaseModel):
    event_id: uuid.UUID


class IncidentOut(BaseModel):
    id: uuid.UUID
    title: str
    description: str | None
    status: str
    severity: str
    priority: str
    assigned_to_user_id: uuid.UUID | None
    acknowledged_at: datetime | None
    resolved_at: datetime | None
    resolution_reason: str | None
    alert_count: int
    created_at: datetime
    updated_at: datetime


@router.get("", response_model=list[IncidentOut])
async def list_incidents(
    status: str | None = Query(default=None),
    severity: str | None = Query(default=None),
    assigned_to_user_id: uuid.UUID | None = Query(default=None),
    ctx: AuthContext = Depends(require_permission("incidents.read")),
    db: AsyncSession = Depends(get_db),
) -> list[IncidentOut]:
    stmt = select(Incident).where(Incident.organization_id == ctx.organization.id)
    if status:
        stmt = stmt.where(Incident.status == status.upper())
    if severity:
        stmt = stmt.where(Incident.severity == severity.lower())
    if assigned_to_user_id:
        stmt = stmt.where(Incident.assigned_to_user_id == assigned_to_user_id)
    stmt = stmt.order_by(Incident.created_at.desc()).limit(100)
    rows = (await db.execute(stmt)).scalars().all()
    return [
        IncidentOut(
            id=i.id,
            title=i.title,
            description=i.description,
            status=i.status,
            severity=i.severity,
            priority=i.priority,
            assigned_to_user_id=i.assigned_to_user_id,
            acknowledged_at=i.acknowledged_at,
            resolved_at=i.resolved_at,
            resolution_reason=i.resolution_reason,
            alert_count=i.alert_count,
            created_at=i.created_at,
            updated_at=i.updated_at,
        )
        for i in rows
    ]


@router.post("", response_model=IncidentOut, status_code=201)
async def create_incident(
    body: IncidentCreate,
    ctx: AuthContext = Depends(require_permission("incidents.manage")),
    db: AsyncSession = Depends(get_db),
) -> IncidentOut:
    inc = Incident(
        organization_id=ctx.organization.id,
        title=body.title.strip(),
        description=body.description,
        status="NEW",
        severity=body.severity,
        priority=body.priority,
        created_by_user_id=ctx.user.id,
    )
    db.add(inc)
    await db.flush()
    for ev_id in body.event_ids:
        ev = (
            await db.execute(
                select(SecurityEvent).where(
                    SecurityEvent.id == ev_id,
                    SecurityEvent.organization_id == ctx.organization.id,
                )
            )
        ).scalar_one_or_none()
        if ev is not None:
            db.add(
                IncidentEvent(
                    organization_id=ctx.organization.id,
                    incident_id=inc.id,
                    event_id=ev.id,
                )
            )
    db.add(
        IncidentTimeline(
            organization_id=ctx.organization.id,
            incident_id=inc.id,
            actor_user_id=ctx.user.id,
            entry_type="incident.created",
            summary="Incident created manually",
            details={"title": inc.title},
        )
    )
    await write_audit_log(
        db,
        organization_id=ctx.organization.id,
        actor_user_id=ctx.user.id,
        actor_email=ctx.user.email,
        action="incident.created",
        resource_type="incident",
        resource_id=str(inc.id),
        request_id=ctx.request_id,
        ip_address=ctx.ip_address,
        metadata={"title": inc.title, "severity": inc.severity},
    )
    await db.commit()
    return IncidentOut(
        id=inc.id,
        title=inc.title,
        description=inc.description,
        status=inc.status,
        severity=inc.severity,
        priority=inc.priority,
        assigned_to_user_id=inc.assigned_to_user_id,
        acknowledged_at=inc.acknowledged_at,
        resolved_at=inc.resolved_at,
        resolution_reason=inc.resolution_reason,
        alert_count=inc.alert_count,
        created_at=inc.created_at,
        updated_at=inc.updated_at,
    )


@router.get("/{incident_id}", response_model=IncidentOut)
async def get_incident(
    incident_id: uuid.UUID,
    ctx: AuthContext = Depends(require_permission("incidents.read")),
    db: AsyncSession = Depends(get_db),
) -> IncidentOut:
    service = IncidentService(db)
    i = await service.get_incident(ctx.organization.id, incident_id)
    return IncidentOut(
        id=i.id,
        title=i.title,
        description=i.description,
        status=i.status,
        severity=i.severity,
        priority=i.priority,
        assigned_to_user_id=i.assigned_to_user_id,
        acknowledged_at=i.acknowledged_at,
        resolved_at=i.resolved_at,
        resolution_reason=i.resolution_reason,
        alert_count=i.alert_count,
        created_at=i.created_at,
        updated_at=i.updated_at,
    )


@router.post("/{incident_id}/transition", response_model=IncidentOut)
async def transition_incident(
    incident_id: uuid.UUID,
    body: IncidentTransition,
    ctx: AuthContext = Depends(require_permission("incidents.manage")),
    db: AsyncSession = Depends(get_db),
) -> IncidentOut:
    service = IncidentService(db)
    i = await service.transition_status(
        organization_id=ctx.organization.id,
        incident_id=incident_id,
        target_status=body.status,
        reason=body.reason,
        actor_user_id=ctx.user.id,
        actor_email=ctx.user.email,
        request_id=ctx.request_id,
        ip_address=ctx.ip_address,
    )
    return IncidentOut(
        id=i.id,
        title=i.title,
        description=i.description,
        status=i.status,
        severity=i.severity,
        priority=i.priority,
        assigned_to_user_id=i.assigned_to_user_id,
        acknowledged_at=i.acknowledged_at,
        resolved_at=i.resolved_at,
        resolution_reason=i.resolution_reason,
        alert_count=i.alert_count,
        created_at=i.created_at,
        updated_at=i.updated_at,
    )


@router.post("/{incident_id}/assign", response_model=IncidentOut)
async def assign_incident(
    incident_id: uuid.UUID,
    body: IncidentAssign,
    ctx: AuthContext = Depends(require_permission("incidents.manage")),
    db: AsyncSession = Depends(get_db),
) -> IncidentOut:
    service = IncidentService(db)
    i = await service.assign_incident(
        organization_id=ctx.organization.id,
        incident_id=incident_id,
        assigned_to_user_id=body.assigned_to_user_id,
        actor_user_id=ctx.user.id,
        actor_email=ctx.user.email,
        request_id=ctx.request_id,
        ip_address=ctx.ip_address,
    )
    return IncidentOut(
        id=i.id,
        title=i.title,
        description=i.description,
        status=i.status,
        severity=i.severity,
        priority=i.priority,
        assigned_to_user_id=i.assigned_to_user_id,
        acknowledged_at=i.acknowledged_at,
        resolved_at=i.resolved_at,
        resolution_reason=i.resolution_reason,
        alert_count=i.alert_count,
        created_at=i.created_at,
        updated_at=i.updated_at,
    )


@router.get("/{incident_id}/notes")
async def list_incident_notes(
    incident_id: uuid.UUID,
    ctx: AuthContext = Depends(require_permission("incidents.read")),
    db: AsyncSession = Depends(get_db),
) -> list[dict]:
    service = IncidentService(db)
    await service.get_incident(ctx.organization.id, incident_id)
    stmt = (
        select(IncidentNote)
        .where(
            IncidentNote.incident_id == incident_id,
            IncidentNote.organization_id == ctx.organization.id,
        )
        .order_by(IncidentNote.created_at.asc())
    )
    notes = (await db.execute(stmt)).scalars().all()
    return [
        {
            "id": str(n.id),
            "author_user_id": str(n.author_user_id) if n.author_user_id else None,
            "content": n.content,
            "created_at": n.created_at.isoformat(),
        }
        for n in notes
    ]


@router.post("/{incident_id}/notes", status_code=201)
async def add_incident_note(
    incident_id: uuid.UUID,
    body: IncidentNoteCreate,
    ctx: AuthContext = Depends(require_permission("incidents.manage")),
    db: AsyncSession = Depends(get_db),
) -> dict:
    service = IncidentService(db)
    note = await service.add_note(
        organization_id=ctx.organization.id,
        incident_id=incident_id,
        content=body.content,
        actor_user_id=ctx.user.id,
        actor_email=ctx.user.email,
        request_id=ctx.request_id,
        ip_address=ctx.ip_address,
    )
    return {
        "id": str(note.id),
        "content": note.content,
        "created_at": note.created_at.isoformat(),
    }


@router.post("/{incident_id}/events", status_code=201)
async def link_event_to_incident(
    incident_id: uuid.UUID,
    body: IncidentLinkEvent,
    ctx: AuthContext = Depends(require_permission("incidents.manage")),
    db: AsyncSession = Depends(get_db),
) -> dict:
    service = IncidentService(db)
    inc = await service.get_incident(ctx.organization.id, incident_id)
    ev = (
        await db.execute(
            select(SecurityEvent).where(
                SecurityEvent.id == body.event_id,
                SecurityEvent.organization_id == ctx.organization.id,
            )
        )
    ).scalar_one_or_none()
    if ev is None:
        raise NotFoundError("Security event not found.")

    existing = (
        await db.execute(
            select(IncidentEvent).where(
                IncidentEvent.incident_id == inc.id,
                IncidentEvent.event_id == ev.id,
            )
        )
    ).scalar_one_or_none()
    if existing is None:
        db.add(
            IncidentEvent(
                organization_id=ctx.organization.id,
                incident_id=inc.id,
                event_id=ev.id,
            )
        )
        db.add(
            IncidentTimeline(
                organization_id=ctx.organization.id,
                incident_id=inc.id,
                actor_user_id=ctx.user.id,
                entry_type="incident.event_linked",
                summary=f"Linked event {ev.event_type}",
                details={"event_id": str(ev.id)},
            )
        )
        await db.commit()
    return {"status": "linked", "event_id": str(ev.id)}


@router.get("/{incident_id}/events")
async def get_incident_events(
    incident_id: uuid.UUID,
    ctx: AuthContext = Depends(require_permission("incidents.read")),
    db: AsyncSession = Depends(get_db),
) -> list[dict]:
    service = IncidentService(db)
    await service.get_incident(ctx.organization.id, incident_id)
    stmt = (
        select(SecurityEvent)
        .join(IncidentEvent, IncidentEvent.event_id == SecurityEvent.id)
        .where(
            IncidentEvent.incident_id == incident_id,
            SecurityEvent.organization_id == ctx.organization.id,
        )
        .order_by(SecurityEvent.occurred_at.desc())
    )
    events = (await db.execute(stmt)).scalars().all()
    return [
        {
            "id": str(e.id),
            "event_type": e.event_type,
            "event_category": e.event_category,
            "severity": e.severity,
            "source": e.source,
            "actor": e.actor,
            "source_ip": e.source_ip,
            "occurred_at": e.occurred_at.isoformat(),
        }
        for e in events
    ]


@router.get("/{incident_id}/timeline")
async def get_incident_timeline(
    incident_id: uuid.UUID,
    ctx: AuthContext = Depends(require_permission("incidents.read")),
    db: AsyncSession = Depends(get_db),
) -> list[dict]:
    service = IncidentService(db)
    await service.get_incident(ctx.organization.id, incident_id)
    stmt = (
        select(IncidentTimeline)
        .where(
            IncidentTimeline.incident_id == incident_id,
            IncidentTimeline.organization_id == ctx.organization.id,
        )
        .order_by(IncidentTimeline.created_at.asc())
    )
    entries = (await db.execute(stmt)).scalars().all()
    return [
        {
            "id": str(e.id),
            "entry_type": e.entry_type,
            "summary": e.summary,
            "details": e.details,
            "actor_user_id": str(e.actor_user_id) if e.actor_user_id else None,
            "created_at": e.created_at.isoformat(),
        }
        for e in entries
    ]
