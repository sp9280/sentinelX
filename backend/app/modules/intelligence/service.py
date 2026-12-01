import ipaddress
import re
from datetime import UTC
from urllib.parse import urlparse

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import utc_now
from app.core.exceptions import ValidationError
from app.modules.events.models import SecurityEvent
from app.modules.intelligence.models import IndicatorMatch, ThreatIndicator

DOMAIN_RE = re.compile(r"^(?=.{1,253}$)(?!-)[A-Za-z0-9-]{1,63}(?<!-)(\.[A-Za-z0-9-]{1,63})+$")
HASH_RE = re.compile(r"^([a-fA-F0-9]{32}|[a-fA-F0-9]{40}|[a-fA-F0-9]{64})$")


def normalize_and_validate_ioc(indicator_type: str, raw_value: str) -> str:
    t = indicator_type.lower().strip()
    v = raw_value.strip()
    if t == "ip":
        try:
            return str(ipaddress.ip_address(v))
        except ValueError as exc:
            raise ValidationError(f"Invalid IP address indicator: '{v}'") from exc
    elif t == "domain":
        v = v.lower().rstrip(".")
        if not DOMAIN_RE.match(v):
            raise ValidationError(f"Invalid domain indicator: '{v}'")
        return v
    elif t == "url":
        parsed = urlparse(v)
        if parsed.scheme not in {"http", "https"} or not parsed.netloc:
            raise ValidationError(f"Invalid URL indicator: '{v}'")
        return v
    elif t == "hash":
        if not HASH_RE.match(v):
            raise ValidationError("Hash must be a valid MD5, SHA1, or SHA256 hex digest.")
        return v.lower()
    else:
        raise ValidationError(f"Unsupported indicator type: '{indicator_type}'")


def validate_feed_url_safe(url: str) -> None:
    parsed = urlparse(url)
    if parsed.scheme != "https":
        raise ValidationError("Feed URL must use HTTPS.")
    host = parsed.hostname or ""
    if not host or host in {"localhost", "127.0.0.1", "::1"}:
        raise ValidationError("Feed URL cannot target loopback addresses.")
    try:
        ip = ipaddress.ip_address(host)
        if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved:
            raise ValidationError("Feed URL cannot target private or reserved IP ranges.")
    except ValueError:
        pass


class IntelligenceService:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def match_event(self, event: SecurityEvent) -> list[IndicatorMatch]:
        now = utc_now()
        candidates: list[tuple[str, str]] = []
        if event.source_ip:
            candidates.append(("source_ip", event.source_ip))
        if event.destination_ip:
            candidates.append(("destination_ip", event.destination_ip))

        payload = event.payload or {}
        for key in ("domain", "url", "file_hash", "hash"):
            if key in payload and isinstance(payload[key], str):
                candidates.append((f"payload.{key}", payload[key].strip().lower()))

        if not candidates:
            return []

        values = [c[1] for c in candidates]
        stmt = select(ThreatIndicator).where(
            ThreatIndicator.organization_id == event.organization_id,
            ThreatIndicator.status.in_(["SUSPICIOUS", "CONFIRMED"]),
            ThreatIndicator.value.in_(values),
        )
        indicators = (await self.db.execute(stmt)).scalars().all()
        if not indicators:
            return []

        matches: list[IndicatorMatch] = []
        for ind in indicators:
            if ind.expires_at:
                exp = (
                    ind.expires_at if ind.expires_at.tzinfo else ind.expires_at.replace(tzinfo=UTC)
                )
                if exp <= now:
                    continue
            for field_name, val in candidates:
                if val == ind.value:
                    ind.last_seen_at = now
                    m = IndicatorMatch(
                        organization_id=event.organization_id,
                        indicator_id=ind.id,
                        event_id=event.id,
                        matched_field=field_name,
                        matched_value=val,
                    )
                    self.db.add(m)
                    matches.append(m)
        return matches
