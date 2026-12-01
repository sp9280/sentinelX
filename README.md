# SentinelX — Defensive Cybersecurity Monitoring Platform

SentinelX is a full-stack defensive security operations (SOC/SIEM-inspired) platform built with **FastAPI**, **React + Vite**, **PostgreSQL**, **Redis**, **Celery**, and **WebSockets**.

## Core Capabilities

- **Multi-Tenant Identity & RBAC**: Argon2id password hashing, short-lived JWT access tokens, rotating refresh sessions with reuse detection, organization-scoped permissions, and API credentials.
- **Asset Inventory**: Register and monitor servers, workstations, databases, applications, and network devices with lifecycle status (`REGISTERED -> ACTIVE -> STALE -> INACTIVE`) and CSV bulk import.
- **Event Ingestion & Normalization**: Authenticated batch ingestion, canonical event schema, timestamp & severity normalization, idempotent deduplication, and transactional outbox publishing.
- **Event Explorer**: Server-side paginated search, multi-dimensional filtering, saved searches, JSON payload inspection, and async CSV export.
- **Declarative Detection Engine**: Safe JSON rule schema (equality, membership, numeric, string, existence, and time-windowed `group_by` threshold rules), rule versioning, sample-event testing, and suppression/cooldown.
- **Incident Management**: Validated state machine (`NEW -> OPEN -> INVESTIGATING -> CONTAINED -> RESOLVED -> CLOSED` + `FALSE_POSITIVE`), correlation keys, analyst assignment, notes, linked evidence, and chronological timeline.
- **Threat Intelligence**: IOC tracking (IPv4/IPv6, domain, URL, file hash), confidence & expiration, safe feed import, and event matching.
- **Behavior Analytics (UEBA)**: Rolling statistical baselines for users and assets with explainable anomaly scores.
- **Real-Time & Notifications**: Redis Pub/Sub + authenticated organization-scoped WebSockets (`/ws/v1/*`), in-app notifications, preferences, and delivery tracking.
- **Audit & Analytics**: Immutable-style service-level audit trail, MTTA/MTTR metrics, Prometheus `/metrics`, and Docker Compose deployment.

## Quick Start

### 1. Start Infrastructure (PostgreSQL & Redis)

```bash
docker compose up -d postgres redis
```

### 2. Backend Setup

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
alembic upgrade head
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

### 3. Frontend Setup

```bash
cd frontend
npm install
cp .env.example .env
npm run dev
```

### 4. Seed Demo Data & Synthetic Events

```bash
cd backend
source .venv/bin/activate
python -m app.seed
```

### 5. Run Tests

```bash
cd backend && pytest -q
cd frontend && npm run test
```

## Documentation

- [Requirements](requirements.md)
- [Software Requirements Specification (SRS)](docs/product/SRS.md)
- [Module Requirements Specification (MRS)](docs/product/MRS.md)
- [How SentinelX Was Created](docs/HOW_IT_WAS_CREATED.md)
- [Changelog](CHANGELOG.md)
- [Agent Overview](.agents/overview.md)
- Full docs directory: [`docs/`](docs/)
