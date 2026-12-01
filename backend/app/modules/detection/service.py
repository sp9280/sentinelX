from datetime import timedelta
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import utc_now
from app.modules.detection.engine import evaluate_single_event_conditions
from app.modules.detection.models import (
    DetectionRule,
    DetectionSuppression,
    EventMatch,
)
from app.modules.events.models import SecurityEvent


def _event_to_dict(ev: SecurityEvent) -> dict[str, Any]:
    return {
        "id": str(ev.id),
        "event_type": ev.event_type,
        "event_category": ev.event_category,
        "severity": ev.severity,
        "source": ev.source,
        "actor": ev.actor,
        "source_ip": ev.source_ip,
        "destination_ip": ev.destination_ip,
        "asset_id": str(ev.asset_id) if ev.asset_id else None,
        "payload": ev.payload or {},
    }


class DetectionService:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def evaluate_event(self, event: SecurityEvent) -> list[EventMatch]:
        rules = (
            (
                await self.db.execute(
                    select(DetectionRule).where(
                        DetectionRule.organization_id == event.organization_id,
                        DetectionRule.enabled.is_(True),
                    )
                )
            )
            .scalars()
            .all()
        )

        if not rules:
            return []

        ev_dict = _event_to_dict(event)
        matches: list[EventMatch] = []

        for rule in rules:
            cond = rule.conditions or {}
            ok, matched_fields = evaluate_single_event_conditions(ev_dict, cond)
            if not ok:
                continue

            group_by: list[str] = cond.get("group_by") or []
            threshold: int = cond.get("threshold") or 1
            window_seconds: int = cond.get("window_seconds") or 300

            group_values = {f: ev_dict.get(f) for f in group_by}
            group_key = "|".join(f"{k}={group_values[k]}" for k in sorted(group_values)) or "global"

            # Check time-window threshold if threshold > 1
            observed_count = 1
            if threshold > 1:
                cutoff = event.occurred_at - timedelta(seconds=window_seconds)
                stmt = select(SecurityEvent).where(
                    SecurityEvent.organization_id == event.organization_id,
                    SecurityEvent.occurred_at >= cutoff,
                    SecurityEvent.occurred_at <= event.occurred_at,
                )
                for gf in group_by:
                    col = getattr(SecurityEvent, gf, None)
                    if col is not None:
                        stmt = stmt.where(col == getattr(event, gf))
                recent = (await self.db.execute(stmt)).scalars().all()
                matching_recent = [
                    r
                    for r in recent
                    if evaluate_single_event_conditions(_event_to_dict(r), cond)[0]
                ]
                observed_count = len(matching_recent)
                if observed_count < threshold:
                    continue

            # Check suppression / cooldown
            now = utc_now()
            supp = (
                await self.db.execute(
                    select(DetectionSuppression).where(
                        DetectionSuppression.organization_id == event.organization_id,
                        DetectionSuppression.rule_id == rule.id,
                        DetectionSuppression.group_key == group_key,
                    )
                )
            ).scalar_one_or_none()
            if supp is not None and supp.suppressed_until.replace(tzinfo=now.tzinfo) > now:
                continue

            evidence = {
                "rule_name": rule.name,
                "matched_fields": matched_fields,
                "group_by": group_values,
                "threshold": threshold,
                "observed_count": observed_count,
                "window_seconds": window_seconds,
            }
            match = EventMatch(
                organization_id=event.organization_id,
                rule_id=rule.id,
                event_id=event.id,
                rule_version=rule.version,
                severity=rule.severity,
                evidence=evidence,
            )
            self.db.add(match)
            rule.match_count += 1
            rule.last_matched_at = now

            if rule.cooldown_seconds > 0:
                until = now + timedelta(seconds=rule.cooldown_seconds)
                if supp is None:
                    self.db.add(
                        DetectionSuppression(
                            organization_id=event.organization_id,
                            rule_id=rule.id,
                            group_key=group_key,
                            suppressed_until=until,
                            reason="cooldown",
                        )
                    )
                else:
                    supp.suppressed_until = until

            await self.db.flush()
            matches.append(match)

            # Correlate into an incident
            from app.modules.incidents.service import IncidentService

            inc_service = IncidentService(self.db)
            await inc_service.correlate_detection(
                organization_id=event.organization_id,
                rule=rule,
                event=event,
                evidence=evidence,
            )

        return matches
