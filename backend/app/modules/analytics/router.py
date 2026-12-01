import csv
import io
import uuid
from datetime import UTC, datetime, timedelta

import httpx
from fastapi import APIRouter, Depends, Query
from fastapi.responses import PlainTextResponse
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import utc_now
from app.core.dependencies import AuthContext, require_permission
from app.core.exceptions import NotFoundError
from app.core.session import get_db
from app.modules.analytics.models import ReportArtifact, ReportJob, SavedSearch
from app.modules.assets.models import Asset
from app.modules.audit.models import AuditLog
from app.modules.audit.service import write_audit_log
from app.modules.behavior.models import BehaviorAnomaly
from app.modules.detection.models import DetectionRule
from app.modules.events.models import SecurityEvent
from app.modules.incidents.models import Incident
from app.modules.intelligence.models import IndicatorMatch, ThreatIndicator

router = APIRouter(tags=["Analytics & Reports"])


class SavedSearchCreate(BaseModel):
    name: str = Field(min_length=2, max_length=150)
    query_params: dict = Field(default_factory=dict)


class ReportCreate(BaseModel):
    report_type: str = Field(
        pattern="^(incident_summary|event_trend|asset_activity|audit_activity)$"
    )
    report_format: str = Field(default="csv", pattern="^(csv)$")
    filters: dict = Field(default_factory=dict)


def _ensure_utc(dt: datetime) -> datetime:
    return dt if dt.tzinfo else dt.replace(tzinfo=UTC)


@router.get("/analytics/overview")
async def get_analytics_overview(
    hours: int = Query(default=24, ge=1, le=720),
    ctx: AuthContext = Depends(require_permission("dashboard.read")),
    db: AsyncSession = Depends(get_db),
) -> dict:
    org_id = ctx.organization.id
    now = utc_now()
    since = now - timedelta(hours=hours)

    total_events = (
        await db.execute(
            select(func.count(SecurityEvent.id)).where(
                SecurityEvent.organization_id == org_id,
                SecurityEvent.occurred_at >= since,
            )
        )
    ).scalar() or 0

    sev_rows = (
        await db.execute(
            select(SecurityEvent.severity, func.count(SecurityEvent.id))
            .where(SecurityEvent.organization_id == org_id, SecurityEvent.occurred_at >= since)
            .group_by(SecurityEvent.severity)
        )
    ).all()
    events_by_severity = {row[0]: row[1] for row in sev_rows}

    cat_rows = (
        await db.execute(
            select(SecurityEvent.event_category, func.count(SecurityEvent.id))
            .where(SecurityEvent.organization_id == org_id, SecurityEvent.occurred_at >= since)
            .group_by(SecurityEvent.event_category)
        )
    ).all()
    events_by_category = {row[0]: row[1] for row in cat_rows}

    incidents = (
        (await db.execute(select(Incident).where(Incident.organization_id == org_id)))
        .scalars()
        .all()
    )
    active_statuses = {"NEW", "OPEN", "INVESTIGATING", "CONTAINED"}
    active_incidents = [i for i in incidents if i.status in active_statuses]
    high_priority_incidents = [i for i in active_incidents if i.severity in {"high", "critical"}]

    mtta_samples = [
        (_ensure_utc(i.acknowledged_at) - _ensure_utc(i.created_at)).total_seconds()
        for i in incidents
        if i.acknowledged_at is not None
    ]
    mttr_samples = [
        (_ensure_utc(i.resolved_at) - _ensure_utc(i.created_at)).total_seconds()
        for i in incidents
        if i.resolved_at is not None
    ]

    total_assets = (
        await db.execute(select(func.count(Asset.id)).where(Asset.organization_id == org_id))
    ).scalar() or 0
    active_assets = (
        await db.execute(
            select(func.count(Asset.id)).where(
                Asset.organization_id == org_id, Asset.status == "ACTIVE"
            )
        )
    ).scalar() or 0

    enabled_rules = (
        await db.execute(
            select(func.count(DetectionRule.id)).where(
                DetectionRule.organization_id == org_id, DetectionRule.enabled.is_(True)
            )
        )
    ).scalar() or 0

    ioc_count = (
        await db.execute(
            select(func.count(ThreatIndicator.id)).where(ThreatIndicator.organization_id == org_id)
        )
    ).scalar() or 0

    ioc_matches = (
        await db.execute(
            select(func.count(IndicatorMatch.id)).where(IndicatorMatch.organization_id == org_id)
        )
    ).scalar() or 0

    anomaly_count = (
        await db.execute(
            select(func.count(BehaviorAnomaly.id)).where(BehaviorAnomaly.organization_id == org_id)
        )
    ).scalar() or 0

    return {
        "time_range_hours": hours,
        "timezone": "UTC",
        "total_events": total_events,
        "events_by_severity": events_by_severity,
        "events_by_category": events_by_category,
        "active_incidents": len(active_incidents),
        "high_priority_incidents": len(high_priority_incidents),
        "total_incidents": len(incidents),
        "mtta_seconds": round(sum(mtta_samples) / len(mtta_samples), 1) if mtta_samples else 0.0,
        "mttr_seconds": round(sum(mttr_samples) / len(mttr_samples), 1) if mttr_samples else 0.0,
        "total_assets": total_assets,
        "active_assets": active_assets,
        "enabled_rules": enabled_rules,
        "ioc_count": ioc_count,
        "ioc_matches": ioc_matches,
        "anomaly_count": anomaly_count,
    }


@router.get("/analytics/events")
async def get_event_trends(
    hours: int = Query(default=24, ge=1, le=720),
    ctx: AuthContext = Depends(require_permission("dashboard.read")),
    db: AsyncSession = Depends(get_db),
) -> dict:
    org_id = ctx.organization.id
    since = utc_now() - timedelta(hours=hours)
    events = (
        await db.execute(
            select(SecurityEvent.occurred_at, SecurityEvent.severity)
            .where(SecurityEvent.organization_id == org_id, SecurityEvent.occurred_at >= since)
            .order_by(SecurityEvent.occurred_at.asc())
        )
    ).all()

    buckets: dict[str, dict] = {}
    for occ, sev in events:
        dt = _ensure_utc(occ)
        label = dt.strftime("%Y-%m-%d %H:00")
        if label not in buckets:
            buckets[label] = {
                "bucket": label,
                "total": 0,
                "critical": 0,
                "high": 0,
                "medium": 0,
                "low": 0,
                "informational": 0,
            }
        buckets[label]["total"] += 1
        if sev in buckets[label]:
            buckets[label][sev] += 1

    return {"time_range_hours": hours, "series": list(buckets.values())}


@router.get("/analytics/incidents")
async def get_incident_analytics(
    ctx: AuthContext = Depends(require_permission("dashboard.read")),
    db: AsyncSession = Depends(get_db),
) -> dict:
    org_id = ctx.organization.id
    status_rows = (
        await db.execute(
            select(Incident.status, func.count(Incident.id))
            .where(Incident.organization_id == org_id)
            .group_by(Incident.status)
        )
    ).all()
    sev_rows = (
        await db.execute(
            select(Incident.severity, func.count(Incident.id))
            .where(Incident.organization_id == org_id)
            .group_by(Incident.severity)
        )
    ).all()
    return {
        "by_status": {r[0]: r[1] for r in status_rows},
        "by_severity": {r[0]: r[1] for r in sev_rows},
    }


@router.get("/analytics/assets")
async def get_asset_analytics(
    ctx: AuthContext = Depends(require_permission("dashboard.read")),
    db: AsyncSession = Depends(get_db),
) -> dict:
    org_id = ctx.organization.id
    status_rows = (
        await db.execute(
            select(Asset.status, func.count(Asset.id))
            .where(Asset.organization_id == org_id)
            .group_by(Asset.status)
        )
    ).all()
    noisy_rows = (
        await db.execute(
            select(Asset.id, Asset.hostname, func.count(SecurityEvent.id).label("cnt"))
            .join(SecurityEvent, SecurityEvent.asset_id == Asset.id)
            .where(Asset.organization_id == org_id)
            .group_by(Asset.id, Asset.hostname)
            .order_by(func.count(SecurityEvent.id).desc())
            .limit(10)
        )
    ).all()
    return {
        "by_status": {r[0]: r[1] for r in status_rows},
        "top_noisy_assets": [
            {"asset_id": str(r[0]), "hostname": r[1], "event_count": r[2]} for r in noisy_rows
        ],
    }


@router.get("/saved-searches")
async def list_saved_searches(
    ctx: AuthContext = Depends(require_permission("events.read")),
    db: AsyncSession = Depends(get_db),
) -> list[dict]:
    stmt = (
        select(SavedSearch)
        .where(
            SavedSearch.organization_id == ctx.organization.id,
            SavedSearch.user_id == ctx.user.id,
        )
        .order_by(SavedSearch.created_at.desc())
    )
    rows = (await db.execute(stmt)).scalars().all()
    return [
        {
            "id": str(r.id),
            "name": r.name,
            "query_params": r.query_params,
            "created_at": r.created_at.isoformat(),
        }
        for r in rows
    ]


@router.post("/saved-searches", status_code=201)
async def create_saved_search(
    body: SavedSearchCreate,
    ctx: AuthContext = Depends(require_permission("events.read")),
    db: AsyncSession = Depends(get_db),
) -> dict:
    s = SavedSearch(
        organization_id=ctx.organization.id,
        user_id=ctx.user.id,
        name=body.name.strip(),
        query_params=body.query_params,
    )
    db.add(s)
    await db.commit()
    return {"id": str(s.id), "name": s.name, "query_params": s.query_params}


@router.get("/reports")
async def list_reports(
    ctx: AuthContext = Depends(require_permission("dashboard.read")),
    db: AsyncSession = Depends(get_db),
) -> list[dict]:
    stmt = (
        select(ReportJob)
        .where(ReportJob.organization_id == ctx.organization.id)
        .order_by(ReportJob.created_at.desc())
        .limit(50)
    )
    rows = (await db.execute(stmt)).scalars().all()
    return [
        {
            "id": str(r.id),
            "report_type": r.report_type,
            "report_format": r.report_format,
            "status": r.status,
            "filters": r.filters,
            "created_at": r.created_at.isoformat(),
            "completed_at": r.completed_at.isoformat() if r.completed_at else None,
        }
        for r in rows
    ]


@router.post("/reports", status_code=201)
async def create_report(
    body: ReportCreate,
    ctx: AuthContext = Depends(require_permission("reports.create")),
    db: AsyncSession = Depends(get_db),
) -> dict:
    org_id = ctx.organization.id
    buf = io.StringIO()
    writer = csv.writer(buf)

    if body.report_type == "incident_summary":
        writer.writerow(
            ["id", "title", "status", "severity", "priority", "alert_count", "created_at"]
        )
        rows = (
            (
                await db.execute(
                    select(Incident)
                    .where(Incident.organization_id == org_id)
                    .order_by(Incident.created_at.desc())
                )
            )
            .scalars()
            .all()
        )
        for r in rows:
            writer.writerow(
                [
                    str(r.id),
                    r.title,
                    r.status,
                    r.severity,
                    r.priority,
                    r.alert_count,
                    r.created_at.isoformat(),
                ]
            )
    elif body.report_type == "asset_activity":
        writer.writerow(
            [
                "id",
                "hostname",
                "asset_type",
                "ip_address",
                "environment",
                "criticality",
                "status",
                "last_seen_at",
            ]
        )
        rows = (
            (await db.execute(select(Asset).where(Asset.organization_id == org_id))).scalars().all()
        )
        for r in rows:
            writer.writerow(
                [
                    str(r.id),
                    r.hostname,
                    r.asset_type,
                    r.ip_address or "",
                    r.environment,
                    r.criticality,
                    r.status,
                    r.last_seen_at.isoformat() if r.last_seen_at else "",
                ]
            )
    elif body.report_type == "audit_activity":
        writer.writerow(
            ["id", "actor_email", "action", "resource_type", "resource_id", "created_at"]
        )
        rows = (
            (
                await db.execute(
                    select(AuditLog)
                    .where(AuditLog.organization_id == org_id)
                    .order_by(AuditLog.created_at.desc())
                    .limit(500)
                )
            )
            .scalars()
            .all()
        )
        for r in rows:
            writer.writerow(
                [
                    str(r.id),
                    r.actor_email or "",
                    r.action,
                    r.resource_type,
                    r.resource_id or "",
                    r.created_at.isoformat(),
                ]
            )
    else:
        writer.writerow(
            [
                "id",
                "event_type",
                "category",
                "severity",
                "source",
                "actor",
                "source_ip",
                "occurred_at",
            ]
        )
        rows = (
            (
                await db.execute(
                    select(SecurityEvent)
                    .where(SecurityEvent.organization_id == org_id)
                    .order_by(SecurityEvent.occurred_at.desc())
                    .limit(500)
                )
            )
            .scalars()
            .all()
        )
        for r in rows:
            writer.writerow(
                [
                    str(r.id),
                    r.event_type,
                    r.event_category,
                    r.severity,
                    r.source,
                    r.actor or "",
                    r.source_ip or "",
                    r.occurred_at.isoformat(),
                ]
            )

    job = ReportJob(
        organization_id=org_id,
        created_by_user_id=ctx.user.id,
        report_type=body.report_type,
        report_format=body.report_format,
        status="COMPLETED",
        filters=body.filters,
        completed_at=utc_now(),
    )
    db.add(job)
    await db.flush()

    artifact = ReportArtifact(
        organization_id=org_id,
        report_job_id=job.id,
        filename=f"sentinelx-{body.report_type}-{utc_now().strftime('%Y%m%d-%H%M%S')}.csv",
        content_type="text/csv",
        content_text=buf.getvalue(),
    )
    db.add(artifact)
    await write_audit_log(
        db,
        organization_id=org_id,
        actor_user_id=ctx.user.id,
        actor_email=ctx.user.email,
        action="report.generated",
        resource_type="report_job",
        resource_id=str(job.id),
        request_id=ctx.request_id,
        ip_address=ctx.ip_address,
        metadata={"report_type": body.report_type},
    )
    await db.commit()
    return {
        "id": str(job.id),
        "report_type": job.report_type,
        "status": job.status,
        "filename": artifact.filename,
    }


@router.get("/reports/{report_id}/download")
async def download_report(
    report_id: uuid.UUID,
    ctx: AuthContext = Depends(require_permission("dashboard.read")),
    db: AsyncSession = Depends(get_db),
) -> PlainTextResponse:
    art = (
        await db.execute(
            select(ReportArtifact).where(
                ReportArtifact.report_job_id == report_id,
                ReportArtifact.organization_id == ctx.organization.id,
            )
        )
    ).scalar_one_or_none()
    if art is None:
        raise NotFoundError("Report artifact not found.")
    return PlainTextResponse(
        content=art.content_text,
        media_type=art.content_type,
        headers={"Content-Disposition": f'attachment; filename="{art.filename}"'},
    )


FALLBACK_HEADLINES = [
    {
        "rank": 1,
        "title": "CISA Issues Advisory on Critical Edge Appliance Vulnerabilities",
        "source": "CISA Advisories",
        "category": "Vulnerability",
    },
    {
        "rank": 2,
        "title": "Zero-Trust Identity Controls Reduce Lateral Movement in Enterprise SOCs",
        "source": "SecurityWeek",
        "category": "Architecture",
    },
    {
        "rank": 3,
        "title": "Open-Source SIEM Adoption Grows Among Mid-Market Security Teams",
        "source": "Dark Reading",
        "category": "SOC Ops",
    },
    {
        "rank": 4,
        "title": "NIST Releases Updated Guidance on Automated Incident Response Playbooks",
        "source": "NIST Cyber",
        "category": "Governance",
    },
    {
        "rank": 5,
        "title": "Cloud IAM Misconfigurations Remain Top Initial Access Vector in 2026",
        "source": "CloudSec Brief",
        "category": "Cloud",
    },
    {
        "rank": 6,
        "title": "Linux Kernel Hardening Patches Address eBPF Privilege Escalation Vector",
        "source": "LWN Security",
        "category": "OS Security",
    },
    {
        "rank": 7,
        "title": "TLS 1.3 Adoption Surpasses 92% Across Public Financial Infrastructure",
        "source": "NetSec Monitor",
        "category": "Network",
    },
    {
        "rank": 8,
        "title": "Supply-Chain Artifact Signing Becomes Mandatory for Enterprise CI/CD",
        "source": "DevSecOps Today",
        "category": "Supply Chain",
    },
    {
        "rank": 9,
        "title": "Behavioral Anomaly Detection Cuts Mean Time to Acknowledge by 38%",
        "source": "SOC Metrics Lab",
        "category": "Analytics",
    },
    {
        "rank": 10,
        "title": "Threat Intelligence Sharing Standards Expand STIX/TAXII 2.1 Telemetry",
        "source": "OASIS CTI",
        "category": "Threat Intel",
    },
]


@router.get("/analytics/briefing")
async def get_daily_briefing(
    lat: float = Query(default=28.6139, ge=-90, le=90),
    lon: float = Query(default=77.2090, ge=-180, le=180),
    city: str = Query(default="New Delhi"),
    ctx: AuthContext = Depends(require_permission("dashboard.read")),
) -> dict:
    weather = {
        "city": city,
        "temperature_c": 22.4,
        "wind_kmh": 11.2,
        "condition": "Clear Sky",
        "humidity_pct": 48,
        "source": "fallback",
        "updated_at": utc_now().isoformat(),
    }
    try:
        async with httpx.AsyncClient(timeout=3.0) as client:
            resp = await client.get(
                "https://api.open-meteo.com/v1/forecast",
                params={
                    "latitude": lat,
                    "longitude": lon,
                    "current": "temperature_2m,relative_humidity_2m,wind_speed_10m,weather_code",
                },
            )
            if resp.status_code == 200:
                cur = resp.json().get("current", {})
                code = cur.get("weather_code", 0)
                cond = (
                    "Clear Sky"
                    if code == 0
                    else "Partly Cloudy"
                    if code in {1, 2, 3}
                    else "Foggy"
                    if code in {45, 48}
                    else "Rain / Showers"
                    if code >= 51
                    else "Overcast"
                )
                weather = {
                    "city": city,
                    "temperature_c": cur.get("temperature_2m", 22.4),
                    "wind_kmh": cur.get("wind_speed_10m", 11.2),
                    "humidity_pct": cur.get("relative_humidity_2m", 48),
                    "condition": cond,
                    "source": "open-meteo",
                    "updated_at": utc_now().isoformat(),
                }
    except Exception:
        pass

    return {
        "weather": weather,
        "headlines": FALLBACK_HEADLINES[:10],
    }
