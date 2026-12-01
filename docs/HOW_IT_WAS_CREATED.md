# How SentinelX Was Created

This document records the engineering sequence used to build SentinelX from blueprint to verified full-stack platform.

## 1. Phase-by-Phase Construction
1. **Foundation & Governance**: Created the monorepo layout (`backend/`, `frontend/`, `docs/`, `infra/`, `.github/workflows/`), Docker Compose stack (PostgreSQL 16, Redis 7, FastAPI, Celery, React, Nginx), and security/architecture documentation.
2. **Database & Alembic Migrations**: Modeled all 32+ tables using SQLAlchemy 2.0 async ORM with UUID primary keys, UTC `TIMESTAMPTZ` columns, portable `JSON`/`JSONB` types, and generated/verified the initial Alembic migration (`5964373c682c_initial_schema.py`).
3. **Core Infrastructure & Auth/RBAC**: Implemented `Settings`, `RequestContextMiddleware`, `SecurityHeadersMiddleware`, `BodySizeLimitMiddleware`, Redis-backed rate limiting, Prometheus metrics, Argon2id hashing, JWT access tokens, rotating refresh sessions with family reuse detection, and 16-permission RBAC.
4. **End-to-End SOC Pipeline**: Built the asset & source credential registry, canonical event normalizer with secret redaction and deduplication, declarative JSON detection engine with time-windowed thresholds and cooldowns, incident correlation & state machine, threat intelligence IOC matching, statistical behavior analytics, notifications, audit logging, analytics/MTTA/MTTR, CSV reporting, and WebSockets.
5. **Frontend Application**: Built the React + Vite SPA with adaptive `light`/`dark`/`system` CSS tokens, Zustand theme/auth stores, TanStack Query server state, `Ctrl/Cmd+K` command palette, Recharts visualizations, and all 11 SOC operational views.
6. **Verification**: Verified with `pytest` (auth, refresh reuse detection, RBAC, cross-tenant isolation, full ingestion-to-report pipeline), `ruff check`, `vitest`, `eslint`, and `vite build`.
