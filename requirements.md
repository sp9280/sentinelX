# SentinelX — Product & Technical Requirements

## 1. Purpose
SentinelX is a defensive cybersecurity monitoring and threat-intelligence platform (SOC/SIEM-inspired) for collecting, normalizing, analyzing, correlating, and investigating security events from an organization's authorized infrastructure.

## 2. Core Principles
1. **Defensive by design**: Monitors authorized assets and supplied telemetry only; no offensive scanning, exploitation, or arbitrary code execution from logs or rules.
2. **Tenant isolation**: Every organization-scoped resource is isolated at both the API and database layers.
3. **Traceability**: Security-relevant actions and state transitions are recorded in an immutable-style audit trail.
4. **Asynchronous processing**: Ingestion acknowledges valid batches quickly and supports background worker queues via Celery + Redis + transactional outbox.
5. **Explainable detection**: Every rule match and behavioral anomaly includes supporting evidence, time window, and field provenance.

## 3. Functional Requirements Summary
- **Identity & RBAC**: Argon2id password hashing, 15-minute JWT access tokens, rotating refresh sessions with reuse detection, 6 system roles, 16 granular permissions, invitations, and API credentials.
- **Asset Inventory**: Register servers, workstations, databases, applications, and network devices; track status (`REGISTERED -> ACTIVE -> STALE -> INACTIVE`), tags, and validated CSV bulk import.
- **Event Ingestion & Explorer**: Source-key (`X-Source-Key`) batch ingestion, canonical normalization, secret redaction, deduplication, server-side paginated search, saved searches, and synthetic fixture replay.
- **Detection Engine**: Constrained JSON rule schema (allowlisted fields and operators, time-windowed `group_by` thresholds), versioning, sample-event testing, and per-rule cooldowns.
- **Incident Management**: Validated state machine (`NEW -> OPEN -> INVESTIGATING -> CONTAINED -> RESOLVED -> CLOSED` + `FALSE_POSITIVE`), correlation keys, notes, assignments, and chronological timeline.
- **Threat Intelligence**: IOC storage (IPv4/IPv6, domain, URL, MD5/SHA1/SHA256), confidence, expiration, safe feed import, and event matching.
- **Behavior Analytics**: Rolling per-user/entity baselines with cold-start protection and explainable anomaly scores.
- **Notifications & Real-Time**: In-app notifications, preferences, unread counts, and organization-scoped WebSockets (`/ws/v1/*`) backed by Redis Pub/Sub.
- **Analytics, Audit & Deployment**: Overview KPIs, MTTA/MTTR, CSV report exports, Prometheus `/metrics`, Docker Compose, and Nginx reverse proxy.

## 4. Runtime & Tooling Requirements
- **Backend**: Python 3.12+ (tested on 3.14), FastAPI, SQLAlchemy 2.0 (async), Alembic, PostgreSQL 16, Redis 7, Celery 5.4, Ruff, Pytest.
- **Frontend**: Node.js 22+, React 18, Vite 6, TanStack Query, Zustand, Motion, Recharts, Vitest, ESLint.
- **Infrastructure**: Docker & Docker Compose, Nginx 1.27, Prometheus.
