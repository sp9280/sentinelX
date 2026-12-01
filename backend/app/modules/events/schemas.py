import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


class RawEventInput(BaseModel):
    event_type: str = Field(min_length=1, max_length=120)
    event_category: str | None = Field(default=None, max_length=80)
    severity: str | None = Field(default="informational", max_length=32)
    source: str | None = Field(default=None, max_length=120)
    source_event_id: str | None = Field(default=None, max_length=255)
    occurred_at: datetime | str | None = None
    actor: str | dict[str, Any] | None = None
    source_ip: str | None = Field(default=None, max_length=64)
    destination_ip: str | None = Field(default=None, max_length=64)
    asset_id: uuid.UUID | None = None
    asset_hostname: str | None = Field(default=None, max_length=255)
    payload: dict[str, Any] = Field(default_factory=dict)


class IngestBatchRequest(BaseModel):
    events: list[RawEventInput] = Field(min_length=1, max_length=500)


class IngestBatchResponse(BaseModel):
    accepted: int
    duplicates: int
    rejected: int
    event_ids: list[uuid.UUID]


class ReplayRequest(BaseModel):
    scenario: str = Field(default="mixed_baseline")
    count: int = Field(default=25, ge=1, le=200)
    seed: int = Field(default=42)
    asset_hostname: str | None = None


class SecurityEventOut(BaseModel):
    id: uuid.UUID
    organization_id: uuid.UUID
    asset_id: uuid.UUID | None
    source: str
    source_event_id: str | None
    event_type: str
    event_category: str
    severity: str
    occurred_at: datetime
    received_at: datetime
    actor: str | None
    source_ip: str | None
    destination_ip: str | None
    payload: dict[str, Any]
    normalizer_version: str


class PaginatedEventsResponse(BaseModel):
    items: list[SecurityEventOut]
    total: int
    page: int
    page_size: int
    total_pages: int
