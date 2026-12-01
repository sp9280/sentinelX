from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.dependencies import AuthContext, require_permission
from app.core.session import get_db
from app.modules.behavior.models import BehaviorAnomaly, BehaviorBaseline

router = APIRouter(prefix="/behavior", tags=["Behavior Analytics"])


@router.get("/anomalies")
async def list_anomalies(
    ctx: AuthContext = Depends(require_permission("dashboard.read")),
    db: AsyncSession = Depends(get_db),
) -> list[dict]:
    stmt = (
        select(BehaviorAnomaly)
        .where(BehaviorAnomaly.organization_id == ctx.organization.id)
        .order_by(BehaviorAnomaly.detected_at.desc())
        .limit(100)
    )
    rows = (await db.execute(stmt)).scalars().all()
    return [
        {
            "id": str(r.id),
            "entity_type": r.entity_type,
            "entity_id": r.entity_id,
            "anomaly_type": r.anomaly_type,
            "score": r.score,
            "observed_value": r.observed_value,
            "expected_range": r.expected_range,
            "explanation": r.explanation,
            "event_id": str(r.event_id) if r.event_id else None,
            "detected_at": r.detected_at.isoformat(),
        }
        for r in rows
    ]


@router.get("/baselines")
async def list_baselines(
    ctx: AuthContext = Depends(require_permission("dashboard.read")),
    db: AsyncSession = Depends(get_db),
) -> list[dict]:
    stmt = (
        select(BehaviorBaseline)
        .where(BehaviorBaseline.organization_id == ctx.organization.id)
        .order_by(BehaviorBaseline.sample_count.desc())
        .limit(100)
    )
    rows = (await db.execute(stmt)).scalars().all()
    return [
        {
            "id": str(r.id),
            "entity_type": r.entity_type,
            "entity_id": r.entity_id,
            "metric_name": r.metric_name,
            "sample_count": r.sample_count,
            "known_values": r.known_values,
            "window_days": r.window_days,
        }
        for r in rows
    ]
