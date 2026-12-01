import uuid
from datetime import datetime
from typing import Any

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.dependencies import AuthContext, require_permission
from app.core.exceptions import NotFoundError, ValidationError
from app.core.session import get_db
from app.modules.audit.service import write_audit_log
from app.modules.detection.engine import (
    evaluate_single_event_conditions,
    validate_rule_conditions,
)
from app.modules.detection.models import DetectionRule, DetectionRuleVersion, EventMatch

router = APIRouter(prefix="/detection/rules", tags=["Detection Rules"])


class RuleCreate(BaseModel):
    name: str = Field(min_length=3, max_length=180)
    description: str | None = None
    severity: str = Field(default="medium", pattern="^(informational|low|medium|high|critical)$")
    conditions: dict[str, Any]
    cooldown_seconds: int = Field(default=300, ge=0, le=86400)
    enabled: bool = False


class RuleUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=3, max_length=180)
    description: str | None = None
    severity: str | None = Field(default=None, pattern="^(informational|low|medium|high|critical)$")
    conditions: dict[str, Any] | None = None
    cooldown_seconds: int | None = Field(default=None, ge=0, le=86400)


class RuleTestRequest(BaseModel):
    sample_events: list[dict[str, Any]] = Field(min_length=1, max_length=50)


class RuleOut(BaseModel):
    id: uuid.UUID
    name: str
    description: str | None
    severity: str
    status: str
    enabled: bool
    conditions: dict[str, Any]
    cooldown_seconds: int
    version: int
    match_count: int
    last_matched_at: datetime | None
    created_at: datetime


@router.get("", response_model=list[RuleOut])
async def list_rules(
    ctx: AuthContext = Depends(require_permission("rules.read")),
    db: AsyncSession = Depends(get_db),
) -> list[RuleOut]:
    stmt = (
        select(DetectionRule)
        .where(DetectionRule.organization_id == ctx.organization.id)
        .order_by(DetectionRule.created_at.desc())
    )
    rules = (await db.execute(stmt)).scalars().all()
    return [
        RuleOut(
            id=r.id,
            name=r.name,
            description=r.description,
            severity=r.severity,
            status=r.status,
            enabled=r.enabled,
            conditions=r.conditions,
            cooldown_seconds=r.cooldown_seconds,
            version=r.version,
            match_count=r.match_count,
            last_matched_at=r.last_matched_at,
            created_at=r.created_at,
        )
        for r in rules
    ]


@router.post("", response_model=RuleOut, status_code=201)
async def create_rule(
    body: RuleCreate,
    ctx: AuthContext = Depends(require_permission("rules.manage")),
    db: AsyncSession = Depends(get_db),
) -> RuleOut:
    errors = validate_rule_conditions(body.conditions)
    if errors:
        raise ValidationError("; ".join(errors))

    rule = DetectionRule(
        organization_id=ctx.organization.id,
        name=body.name.strip(),
        description=body.description,
        severity=body.severity,
        status="ENABLED" if body.enabled else "DRAFT",
        enabled=body.enabled,
        conditions=body.conditions,
        cooldown_seconds=body.cooldown_seconds,
        version=1,
        created_by_user_id=ctx.user.id,
    )
    db.add(rule)
    await db.flush()
    db.add(
        DetectionRuleVersion(
            organization_id=ctx.organization.id,
            rule_id=rule.id,
            version=1,
            conditions=rule.conditions,
            severity=rule.severity,
            changed_by_user_id=ctx.user.id,
        )
    )
    await write_audit_log(
        db,
        organization_id=ctx.organization.id,
        actor_user_id=ctx.user.id,
        actor_email=ctx.user.email,
        action="detection_rule.created",
        resource_type="detection_rule",
        resource_id=str(rule.id),
        request_id=ctx.request_id,
        ip_address=ctx.ip_address,
        metadata={"name": rule.name, "severity": rule.severity},
    )
    await db.commit()
    return RuleOut(
        id=rule.id,
        name=rule.name,
        description=rule.description,
        severity=rule.severity,
        status=rule.status,
        enabled=rule.enabled,
        conditions=rule.conditions,
        cooldown_seconds=rule.cooldown_seconds,
        version=rule.version,
        match_count=rule.match_count,
        last_matched_at=rule.last_matched_at,
        created_at=rule.created_at,
    )


@router.get("/{rule_id}", response_model=RuleOut)
async def get_rule(
    rule_id: uuid.UUID,
    ctx: AuthContext = Depends(require_permission("rules.read")),
    db: AsyncSession = Depends(get_db),
) -> RuleOut:
    rule = (
        await db.execute(
            select(DetectionRule).where(
                DetectionRule.id == rule_id,
                DetectionRule.organization_id == ctx.organization.id,
            )
        )
    ).scalar_one_or_none()
    if rule is None:
        raise NotFoundError("Detection rule not found.")
    return RuleOut(
        id=rule.id,
        name=rule.name,
        description=rule.description,
        severity=rule.severity,
        status=rule.status,
        enabled=rule.enabled,
        conditions=rule.conditions,
        cooldown_seconds=rule.cooldown_seconds,
        version=rule.version,
        match_count=rule.match_count,
        last_matched_at=rule.last_matched_at,
        created_at=rule.created_at,
    )


@router.patch("/{rule_id}", response_model=RuleOut)
async def update_rule(
    rule_id: uuid.UUID,
    body: RuleUpdate,
    ctx: AuthContext = Depends(require_permission("rules.manage")),
    db: AsyncSession = Depends(get_db),
) -> RuleOut:
    rule = (
        await db.execute(
            select(DetectionRule).where(
                DetectionRule.id == rule_id,
                DetectionRule.organization_id == ctx.organization.id,
            )
        )
    ).scalar_one_or_none()
    if rule is None:
        raise NotFoundError("Detection rule not found.")

    if body.conditions is not None:
        errors = validate_rule_conditions(body.conditions)
        if errors:
            raise ValidationError("; ".join(errors))
        rule.conditions = body.conditions

    if body.name is not None:
        rule.name = body.name.strip()
    if body.description is not None:
        rule.description = body.description
    if body.severity is not None:
        rule.severity = body.severity
    if body.cooldown_seconds is not None:
        rule.cooldown_seconds = body.cooldown_seconds

    rule.version += 1
    db.add(
        DetectionRuleVersion(
            organization_id=ctx.organization.id,
            rule_id=rule.id,
            version=rule.version,
            conditions=rule.conditions,
            severity=rule.severity,
            changed_by_user_id=ctx.user.id,
        )
    )
    await write_audit_log(
        db,
        organization_id=ctx.organization.id,
        actor_user_id=ctx.user.id,
        actor_email=ctx.user.email,
        action="detection_rule.updated",
        resource_type="detection_rule",
        resource_id=str(rule.id),
        request_id=ctx.request_id,
        ip_address=ctx.ip_address,
        metadata={"version": rule.version},
    )
    await db.commit()
    return RuleOut(
        id=rule.id,
        name=rule.name,
        description=rule.description,
        severity=rule.severity,
        status=rule.status,
        enabled=rule.enabled,
        conditions=rule.conditions,
        cooldown_seconds=rule.cooldown_seconds,
        version=rule.version,
        match_count=rule.match_count,
        last_matched_at=rule.last_matched_at,
        created_at=rule.created_at,
    )


@router.post("/{rule_id}/validate")
async def validate_rule(
    rule_id: uuid.UUID,
    ctx: AuthContext = Depends(require_permission("rules.read")),
    db: AsyncSession = Depends(get_db),
) -> dict:
    rule = (
        await db.execute(
            select(DetectionRule).where(
                DetectionRule.id == rule_id,
                DetectionRule.organization_id == ctx.organization.id,
            )
        )
    ).scalar_one_or_none()
    if rule is None:
        raise NotFoundError("Detection rule not found.")
    errors = validate_rule_conditions(rule.conditions)
    return {"valid": len(errors) == 0, "errors": errors}


@router.post("/{rule_id}/test")
async def test_rule(
    rule_id: uuid.UUID,
    body: RuleTestRequest,
    ctx: AuthContext = Depends(require_permission("rules.read")),
    db: AsyncSession = Depends(get_db),
) -> dict:
    rule = (
        await db.execute(
            select(DetectionRule).where(
                DetectionRule.id == rule_id,
                DetectionRule.organization_id == ctx.organization.id,
            )
        )
    ).scalar_one_or_none()
    if rule is None:
        raise NotFoundError("Detection rule not found.")

    results = []
    matched_count = 0
    for idx, ev in enumerate(body.sample_events):
        ok, fields = evaluate_single_event_conditions(ev, rule.conditions)
        if ok:
            matched_count += 1
        results.append({"index": idx, "matched": ok, "matched_fields": fields})

    if rule.status == "DRAFT" and matched_count > 0:
        rule.status = "TESTED"
        await db.commit()

    return {
        "rule_id": str(rule.id),
        "total_tested": len(body.sample_events),
        "matched_count": matched_count,
        "results": results,
    }


@router.post("/{rule_id}/enable", response_model=RuleOut)
async def enable_rule(
    rule_id: uuid.UUID,
    ctx: AuthContext = Depends(require_permission("rules.manage")),
    db: AsyncSession = Depends(get_db),
) -> RuleOut:
    rule = (
        await db.execute(
            select(DetectionRule).where(
                DetectionRule.id == rule_id,
                DetectionRule.organization_id == ctx.organization.id,
            )
        )
    ).scalar_one_or_none()
    if rule is None:
        raise NotFoundError("Detection rule not found.")
    errors = validate_rule_conditions(rule.conditions)
    if errors:
        raise ValidationError("; ".join(errors))
    rule.enabled = True
    rule.status = "ENABLED"
    await write_audit_log(
        db,
        organization_id=ctx.organization.id,
        actor_user_id=ctx.user.id,
        actor_email=ctx.user.email,
        action="detection_rule.enabled",
        resource_type="detection_rule",
        resource_id=str(rule.id),
        request_id=ctx.request_id,
        ip_address=ctx.ip_address,
    )
    await db.commit()
    return RuleOut(
        id=rule.id,
        name=rule.name,
        description=rule.description,
        severity=rule.severity,
        status=rule.status,
        enabled=rule.enabled,
        conditions=rule.conditions,
        cooldown_seconds=rule.cooldown_seconds,
        version=rule.version,
        match_count=rule.match_count,
        last_matched_at=rule.last_matched_at,
        created_at=rule.created_at,
    )


@router.post("/{rule_id}/disable", response_model=RuleOut)
async def disable_rule(
    rule_id: uuid.UUID,
    ctx: AuthContext = Depends(require_permission("rules.manage")),
    db: AsyncSession = Depends(get_db),
) -> RuleOut:
    rule = (
        await db.execute(
            select(DetectionRule).where(
                DetectionRule.id == rule_id,
                DetectionRule.organization_id == ctx.organization.id,
            )
        )
    ).scalar_one_or_none()
    if rule is None:
        raise NotFoundError("Detection rule not found.")
    rule.enabled = False
    rule.status = "DISABLED"
    await write_audit_log(
        db,
        organization_id=ctx.organization.id,
        actor_user_id=ctx.user.id,
        actor_email=ctx.user.email,
        action="detection_rule.disabled",
        resource_type="detection_rule",
        resource_id=str(rule.id),
        request_id=ctx.request_id,
        ip_address=ctx.ip_address,
    )
    await db.commit()
    return RuleOut(
        id=rule.id,
        name=rule.name,
        description=rule.description,
        severity=rule.severity,
        status=rule.status,
        enabled=rule.enabled,
        conditions=rule.conditions,
        cooldown_seconds=rule.cooldown_seconds,
        version=rule.version,
        match_count=rule.match_count,
        last_matched_at=rule.last_matched_at,
        created_at=rule.created_at,
    )


@router.get("/{rule_id}/versions")
async def get_rule_versions(
    rule_id: uuid.UUID,
    ctx: AuthContext = Depends(require_permission("rules.read")),
    db: AsyncSession = Depends(get_db),
) -> list[dict]:
    stmt = (
        select(DetectionRuleVersion)
        .where(
            DetectionRuleVersion.rule_id == rule_id,
            DetectionRuleVersion.organization_id == ctx.organization.id,
        )
        .order_by(DetectionRuleVersion.version.desc())
    )
    versions = (await db.execute(stmt)).scalars().all()
    return [
        {
            "id": str(v.id),
            "version": v.version,
            "severity": v.severity,
            "conditions": v.conditions,
            "created_at": v.created_at.isoformat(),
        }
        for v in versions
    ]


@router.get("/{rule_id}/matches")
async def get_rule_matches(
    rule_id: uuid.UUID,
    ctx: AuthContext = Depends(require_permission("rules.read")),
    db: AsyncSession = Depends(get_db),
) -> list[dict]:
    stmt = (
        select(EventMatch)
        .where(
            EventMatch.rule_id == rule_id,
            EventMatch.organization_id == ctx.organization.id,
        )
        .order_by(EventMatch.matched_at.desc())
        .limit(50)
    )
    matches = (await db.execute(stmt)).scalars().all()
    return [
        {
            "id": str(m.id),
            "event_id": str(m.event_id),
            "severity": m.severity,
            "evidence": m.evidence,
            "matched_at": m.matched_at.isoformat(),
        }
        for m in matches
    ]
