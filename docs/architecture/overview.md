# SentinelX Architecture Overview

SentinelX is designed as a **modular monolith** backed by PostgreSQL, Redis, Celery workers, and WebSockets.

## High-Level Components

1. **React + Vite SPA (`frontend/`)**: Enterprise SOC interface with adaptive light/dark/system theme, TanStack Query for server state, Zustand for client UI state, Motion for transitions, and live WebSocket updates.
2. **FastAPI Application (`backend/app/`)**: Versioned REST API (`/api/v1`) and WebSocket endpoints (`/ws/v1/*`), structured logging, request ID correlation, Redis-backed rate limiting, and Prometheus `/metrics`.
3. **Modular Domain Layer (`backend/app/modules/`)**:
   - `auth`: Credentials, Argon2id hashing, JWT access tokens, rotating refresh sessions with reuse detection.
   - `organizations`, `users`, `access`: Multi-tenant organization management, memberships, invitations, RBAC roles/permissions, API credentials.
   - `assets`: Infrastructure asset inventory, lifecycle status, tags, CSV bulk import.
   - `events`: Authenticated source ingestion, canonical normalization, deduplication, transactional outbox, and paginated search.
   - `detection`: Declarative JSON rule engine (safe operators, time-window thresholds, `group_by`, suppression/cooldown, versioning, sample testing).
   - `incidents`: Validated state machine, alert-to-incident correlation, assignment, notes, linked evidence, chronological timeline.
   - `intelligence`: Threat indicators (IPv4/IPv6, domain, URL, file hash), confidence, expiry, safe feed import, event matching.
   - `behavior`: Statistical rolling baselines per user/asset with explainable anomaly scores.
   - `notifications`: Persistent in-app notifications, preferences, severity routing, delivery tracking.
   - `audit`: Service-level transactional audit records with secret redaction.
   - `analytics`: KPIs, MTTA/MTTR, event/incident/asset aggregations, saved searches, async report jobs.
4. **PostgreSQL**: Source of truth with UUID primary keys, `TIMESTAMPTZ` UTC timestamps, JSONB payloads, and tenant-scoped queries.
5. **Redis & Celery**: Separate logical queues (`ingestion`, `detection`, `correlation`, `notifications`, `reports`, `maintenance`) and Redis Pub/Sub for multi-worker WebSocket broadcasting.
