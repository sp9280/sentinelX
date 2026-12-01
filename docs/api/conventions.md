# API Conventions

- **Base Path**: `/api/v1`
- **WebSockets**: `/ws/v1/{channel}` (`events`, `incidents`, `notifications`, `dashboard`)
- **Pagination**: `page` (1-indexed), `page_size` (bounded, default 25, max 100), returning `{ items, total, page, page_size, total_pages }`.
- **Timestamps**: ISO 8601 UTC (`Z` suffix).
- **Error Format**:
```json
{
  "error": {
    "code": "RESOURCE_NOT_FOUND",
    "message": "The requested resource was not found.",
    "request_id": "req-uuid"
  }
}
```
- **Authentication**:
  - Interactive users: `Authorization: Bearer <access_jwt>` + HttpOnly `SameSite=Lax` refresh cookie (or body token fallback for API clients).
  - Ingestion sources: `X-Source-Key: <source_secret>` header.
