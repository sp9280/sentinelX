# SentinelX — Agent Quick Overview (Token-Efficient)

Read this file first before scanning the repo.

## Stack & Paths
- **Backend**: `backend/app/` (Python, FastAPI, SQLAlchemy 2.0 async, Alembic, Pydantic v2, Redis, Celery)
- **Frontend**: `frontend/src/` (React 18, Vite 6, TanStack Query, Zustand, Recharts, Motion)
- **Infra/Docs**: `docker-compose.yml`, `infra/`, `docs/`, `requirements.md`, `CHANGELOG.md`

## Core Rules
1. **Tenant isolation**: Always scope queries by `organization_id` from `AuthContext` or `SourceAuthContext` (`backend/app/core/dependencies.py`).
2. **Permissions**: Protect routes with `require_permission("<key>")` (`backend/app/core/permissions.py`).
3. **Audit trail**: Write `write_audit_log(...)` inside the same DB transaction as state changes (`backend/app/modules/audit/service.py`).
4. **No arbitrary code**: Detection rules (`backend/app/modules/detection/engine.py`) allow only declarative JSON operators.
5. **Commit policy**: Commit every logical change to Git and append an entry to `CHANGELOG.md`.

## Module Map (`backend/app/modules/`)
- `auth/` — Argon2id, JWT access, rotating refresh sessions + reuse detection
- `organizations/`, `users/`, `access/` — Multi-tenancy, invitations, RBAC, API keys
- `assets/` — Asset inventory, CSV import, `IngestionSource` + `X-Source-Key`
- `events/` — Batch ingest, `normalizers/generic_json.py`, dedup, outbox, search, `fixture_generator.py`
- `detection/` — Declarative JSON rule engine, windowed `group_by` thresholds, cooldowns
- `incidents/` — State machine (`NEW->OPEN->INVESTIGATING->CONTAINED->RESOLVED->CLOSED` + `FALSE_POSITIVE`), correlation, notes, timeline
- `intelligence/`, `behavior/` — IOC validation/matching, rolling statistical baselines/anomalies
- `notifications/`, `audit/`, `analytics/`, `ws/` — Alerts, audit logs, KPIs/MTTA/MTTR/CSV reports, Redis Pub/Sub WebSockets

## Commands
- Backend test & lint: `cd backend && .venv/bin/pytest -q && .venv/bin/ruff check app tests`
- Frontend test & build: `cd frontend && npm run test && npm run build`
