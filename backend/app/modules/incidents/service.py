import uuid
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import utc_now
from app.core.exceptions import NotFoundError, ValidationError
from app.core.redis_client import publish_org_event
from app.modules.audit.service import write_audit_log
from app.modules.detection.models import DetectionRule
from app.modules.events.models import SecurityEvent
from app.modules.incidents.models import (
    Incident,
    IncidentAssignment,
    IncidentEvent,
    IncidentNote,
    IncidentTimeline,
)

ALLOWED_TRANSITIONS: dict[str, set[str]] = {
    "NEW": {"OPEN", "INVESTIGATING", "FALSE_POSITIVE"},
    "OPEN": {"INVESTIGATING", "CONTAINED", "RESOLVED", "FALSE_POSITIVE"},
    "INVESTIGATING": {"CONTAINED", "RESOLVED", "FALSE_POSITIVE"},
    "CONTAINED": {"RESOLVED", "CLOSED", "INVESTIGATING"},
    "RESOLVED": {"CLOSED", "OPEN"},
    "CLOSED": {"OPEN"},
    "FALSE_POSITIVE": {"OPEN"},
}

SEVERITY_TO_PRIORITY = {
    "critical": "P1",
    "high": "P2",
    "medium": "P3",
    "low": "P4",
    "informational": "P4",
}


class IncidentService:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def correlate_detection(
        self,
        *,
        organization_id: uuid.UUID,
        rule: DetectionRule,
        event: SecurityEvent,
        evidence: dict[str, Any],
    ) -> Incident:
        group_part = "|".join(
            f"{k}={v}" for k, v in sorted((evidence.get("group_by") or {}).items())
        )
        corr_key = f"rule:{rule.id}:{group_part or 'global'}"

        existing = (
            await self.db.execute(
                select(Incident).where(
                    Incident.organization_id == organization_id,
                    Incident.correlation_key == corr_key,
                    Incident.status.in_(["NEW", "OPEN", "INVESTIGATING", "CONTAINED"]),
                )
            )
        ).scalar_one_or_none()

        if existing is not None:
            existing.alert_count += 1
            link_exists = (
                await self.db.execute(
                    select(IncidentEvent).where(
                        IncidentEvent.incident_id == existing.id,
                        IncidentEvent.event_id == event.id,
                    )
                )
            ).scalar_one_or_none()
            if link_exists is None:
                self.db.add(
                    IncidentEvent(
                        organization_id=organization_id,
                        incident_id=existing.id,
                        event_id=event.id,
                    )
                )
            self.db.add(
                IncidentTimeline(
                    organization_id=organization_id,
                    incident_id=existing.id,
                    entry_type="detection.correlated",
                    summary=f"Correlated additional match for rule '{rule.name}'",
                    details={"event_id": str(event.id), "alert_count": existing.alert_count},
                )
            )
            return existing

        incident = Incident(
            organization_id=organization_id,
            title=f"[{rule.severity.upper()}] {rule.name}",
            description=rule.description or f"Triggered by detection rule {rule.name}",
            status="NEW",
            severity=rule.severity,
            priority=SEVERITY_TO_PRIORITY.get(rule.severity, "P3"),
            correlation_key=corr_key,
        )
        self.db.add(incident)
        await self.db.flush()

        self.db.add(
            IncidentEvent(
                organization_id=organization_id,
                incident_id=incident.id,
                event_id=event.id,
            )
        )
        self.db.add(
            IncidentTimeline(
                organization_id=organization_id,
                incident_id=incident.id,
                entry_type="incident.created",
                summary=f"Incident created from rule '{rule.name}'",
                details=evidence,
            )
        )

        # Create in-app notification
        from app.modules.notifications.service import NotificationService

        notif_service = NotificationService(self.db)
        await notif_service.create_org_notification(
            organization_id=organization_id,
            title=incident.title,
            message=f"Detection rule '{rule.name}' matched event {event.event_type}.",
            severity=incident.severity,
            category="incident",
            resource_type="incident",
            resource_id=str(incident.id),
            dedup_key=f"inc:{incident.id}",
        )

        await publish_org_event(
            str(organization_id),
            "incidents",
            {
                "id": str(uuid.uuid4()),
                "type": "incident.created",
                "version": 1,
                "occurred_at": utc_now().isoformat(),
                "data": {
                    "incident_id": str(incident.id),
                    "title": incident.title,
                    "severity": incident.severity,
                    "status": incident.status,
                },
            },
        )
        return incident

    async def get_incident(self, organization_id: uuid.UUID, incident_id: uuid.UUID) -> Incident:
        inc = (
            await self.db.execute(
                select(Incident).where(
                    Incident.id == incident_id,
                    Incident.organization_id == organization_id,
                )
            )
        ).scalar_one_or_none()
        if inc is None:
            raise NotFoundError("Incident not found.")
        return inc

    async def transition_status(
        self,
        *,
        organization_id: uuid.UUID,
        incident_id: uuid.UUID,
        target_status: str,
        reason: str | None,
        actor_user_id: uuid.UUID,
        actor_email: str,
        request_id: str,
        ip_address: str | None,
    ) -> Incident:
        inc = await self.get_incident(organization_id, incident_id)
        target = target_status.upper().strip()
        allowed = ALLOWED_TRANSITIONS.get(inc.status, set())
        if target not in allowed:
            raise ValidationError(f"Invalid state transition from {inc.status} to {target}.")

        previous = inc.status
        inc.status = target
        now = utc_now()
        if target in {"OPEN", "INVESTIGATING"} and inc.acknowledged_at is None:
            inc.acknowledged_at = now
        if target in {"RESOLVED", "CLOSED", "FALSE_POSITIVE"}:
            inc.resolved_at = now
            if reason:
                inc.resolution_reason = reason
        if target == "OPEN" and previous in {"RESOLVED", "CLOSED", "FALSE_POSITIVE"}:
            inc.resolved_at = None

        self.db.add(
            IncidentTimeline(
                organization_id=organization_id,
                incident_id=inc.id,
                actor_user_id=actor_user_id,
                entry_type="incident.status_changed",
                summary=f"Status changed from {previous} to {target}",
                details={"from": previous, "to": target, "reason": reason},
            )
        )
        await write_audit_log(
            self.db,
            organization_id=organization_id,
            actor_user_id=actor_user_id,
            actor_email=actor_email,
            action="incident.transitioned",
            resource_type="incident",
            resource_id=str(inc.id),
            request_id=request_id,
            ip_address=ip_address,
            metadata={"from": previous, "to": target, "reason": reason},
        )
        await self.db.commit()
        return inc

    async def assign_incident(
        self,
        *,
        organization_id: uuid.UUID,
        incident_id: uuid.UUID,
        assigned_to_user_id: uuid.UUID | None,
        actor_user_id: uuid.UUID,
        actor_email: str,
        request_id: str,
        ip_address: str | None,
    ) -> Incident:
        inc = await self.get_incident(organization_id, incident_id)
        inc.assigned_to_user_id = assigned_to_user_id
        if inc.status == "NEW":
            inc.status = "OPEN"
            inc.acknowledged_at = utc_now()

        self.db.add(
            IncidentAssignment(
                organization_id=organization_id,
                incident_id=inc.id,
                assigned_to_user_id=assigned_to_user_id,
                assigned_by_user_id=actor_user_id,
            )
        )
        self.db.add(
            IncidentTimeline(
                organization_id=organization_id,
                incident_id=inc.id,
                actor_user_id=actor_user_id,
                entry_type="incident.assigned",
                summary="Incident assigned" if assigned_to_user_id else "Incident unassigned",
                details={
                    "assigned_to_user_id": str(assigned_to_user_id) if assigned_to_user_id else None
                },
            )
        )
        await write_audit_log(
            self.db,
            organization_id=organization_id,
            actor_user_id=actor_user_id,
            actor_email=actor_email,
            action="incident.assigned",
            resource_type="incident",
            resource_id=str(inc.id),
            request_id=request_id,
            ip_address=ip_address,
            metadata={
                "assigned_to_user_id": str(assigned_to_user_id) if assigned_to_user_id else None
            },
        )
        await self.db.commit()
        return inc

    async def add_note(
        self,
        *,
        organization_id: uuid.UUID,
        incident_id: uuid.UUID,
        content: str,
        actor_user_id: uuid.UUID,
        actor_email: str,
        request_id: str,
        ip_address: str | None,
    ) -> IncidentNote:
        inc = await self.get_incident(organization_id, incident_id)
        note = IncidentNote(
            organization_id=organization_id,
            incident_id=inc.id,
            author_user_id=actor_user_id,
            content=content,
        )
        self.db.add(note)
        self.db.add(
            IncidentTimeline(
                organization_id=organization_id,
                incident_id=inc.id,
                actor_user_id=actor_user_id,
                entry_type="incident.note_added",
                summary="Investigation note added",
                details={"preview": content[:120]},
            )
        )
        await write_audit_log(
            db=self.db,
            organization_id=organization_id,
            actor_user_id=actor_user_id,
            actor_email=actor_email,
            action="incident.note_added",
            resource_type="incident",
            resource_id=str(inc.id),
            request_id=request_id,
            ip_address=ip_address,
        )
        await self.db.commit()
        return note
