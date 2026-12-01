from datetime import UTC, datetime
from typing import Any

from app.core.security import redact_dict

NORMALIZER_VERSION = "1.0.0"

SEVERITY_MAP = {
    "info": "informational",
    "informational": "informational",
    "debug": "informational",
    "notice": "informational",
    "low": "low",
    "warn": "medium",
    "warning": "medium",
    "medium": "medium",
    "high": "high",
    "error": "high",
    "critical": "critical",
    "alert": "critical",
    "emergency": "critical",
}

ALLOWED_CATEGORIES = {
    "authentication",
    "process",
    "network",
    "application",
    "database",
    "system",
    "policy",
}


def normalize_severity(raw: Any) -> str:
    if not raw:
        return "informational"
    key = str(raw).strip().lower()
    return SEVERITY_MAP.get(key, "informational")


def normalize_timestamp(raw: Any) -> datetime:
    if isinstance(raw, datetime):
        return raw.astimezone(UTC) if raw.tzinfo else raw.replace(tzinfo=UTC)
    if isinstance(raw, str) and raw.strip():
        s = raw.strip()
        if s.endswith("Z"):
            s = s[:-1] + "+00:00"
        try:
            dt = datetime.fromisoformat(s)
            return dt.astimezone(UTC) if dt.tzinfo else dt.replace(tzinfo=UTC)
        except ValueError:
            pass
    return datetime.now(UTC)


def extract_actor(raw_actor: Any) -> str | None:
    if raw_actor is None:
        return None
    if isinstance(raw_actor, dict):
        name = raw_actor.get("name") or raw_actor.get("id") or raw_actor.get("email")
        return str(name)[:255] if name else None
    return str(raw_actor)[:255]


def normalize_generic_json(raw: dict[str, Any], default_source: str) -> dict[str, Any]:
    event_type = str(raw.get("event_type") or "generic.event").strip()[:120]
    raw_cat = str(raw.get("event_category") or "").strip().lower()
    if raw_cat not in ALLOWED_CATEGORIES:
        prefix = event_type.split(".")[0].lower()
        raw_cat = prefix if prefix in ALLOWED_CATEGORIES else "application"

    payload = raw.get("payload")
    if not isinstance(payload, dict):
        payload = {"raw_message": str(payload)} if payload is not None else {}

    safe_payload = redact_dict(payload)
    safe_raw = redact_dict(raw)

    return {
        "source": str(raw.get("source") or default_source).strip()[:120],
        "source_event_id": str(raw["source_event_id"])[:255]
        if raw.get("source_event_id")
        else None,
        "event_type": event_type,
        "event_category": raw_cat,
        "severity": normalize_severity(raw.get("severity")),
        "occurred_at": normalize_timestamp(raw.get("occurred_at")),
        "actor": extract_actor(raw.get("actor")),
        "source_ip": str(raw["source_ip"])[:64] if raw.get("source_ip") else None,
        "destination_ip": str(raw["destination_ip"])[:64] if raw.get("destination_ip") else None,
        "asset_hostname": str(raw["asset_hostname"])[:255] if raw.get("asset_hostname") else None,
        "payload": safe_payload,
        "raw_event": safe_raw,
        "normalizer_version": NORMALIZER_VERSION,
    }
