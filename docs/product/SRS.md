# Software Requirements Specification (SRS) — SentinelX

**Document ID**: SX-SRS-001  
**Version**: 1.0  
**Status**: Implemented  

---

## 1. Introduction
### 1.1 Scope
This SRS specifies the functional, interface, security, and non-functional requirements for **SentinelX**, a multi-tenant defensive SOC/SIEM platform.

### 1.2 Intended Users & Roles
| Role | Key Responsibilities |
|---|---|
| Platform Owner | Platform-wide operational oversight |
| Organization Owner | Manage organization settings, users, roles, and API credentials |
| Security Administrator | Configure assets, ingestion sources, detection rules, and access |
| Security Analyst | Search events, investigate incidents, add notes, review IOCs |
| Read-Only Auditor | View events, incidents, intelligence, and audit trails |
| Ingestion Agent | Machine-only event submission via `X-Source-Key` |

---

## 2. System Interfaces
### 2.1 REST API (`/api/v1`)
- Authentication: `POST /auth/login`, `POST /auth/refresh`, `POST /auth/logout`, `POST /auth/logout-all`, `GET /auth/me`, `POST /auth/password/forgot`, `POST /auth/password/reset`, `POST /auth/invitations/accept`.
- Administration: `/organizations/current`, `/users`, `/users/invitations`, `/roles`, `/permissions`, `/api-credentials`.
- Telemetry & Assets: `/assets`, `/assets/import`, `/assets/sources`, `/events/ingest`, `/events/replay`, `/events`, `/events/{id}`.
- Detection & Response: `/detection/rules`, `/incidents`, `/incidents/{id}/transition`, `/incidents/{id}/notes`, `/incidents/{id}/timeline`.
- Intelligence & Behavior: `/intelligence/indicators`, `/intelligence/import`, `/intelligence/matches`, `/behavior/anomalies`, `/behavior/baselines`.
- Observability & Reporting: `/analytics/overview`, `/analytics/events`, `/reports`, `/audit`, `/notifications`, `/health`, `/ready`, `/metrics`.

### 2.2 WebSocket Streams (`/ws/v1/{channel}`)
- Channels: `events`, `incidents`, `notifications`, `dashboard`.
- Authentication: Valid JWT access token passed via `?token=...`; strictly scoped to the token's `org` claim.

---

## 3. Security & Non-Functional Requirements
- **NFR-1 (Password Security)**: Passwords hashed with Argon2id; account lockout after 5 consecutive failures.
- **NFR-2 (Session Security)**: Refresh tokens stored as SHA-256 hashes with family tracking; reuse revokes the entire family.
- **NFR-3 (Tenant Isolation)**: Every organization-scoped query filters by `organization_id` derived from the verified session or source credential.
- **NFR-4 (Safe Rule Evaluation)**: Detection rules use an allowlist of fields and operators; no `eval`, `exec`, SQL fragments, or shell commands.
- **NFR-5 (Secret Redaction)**: Sensitive keys (`password`, `token`, `secret`, `authorization`, `api_key`) are redacted to `[REDACTED]` in event payloads and audit metadata.
- **NFR-6 (Accessibility & Theme)**: Adaptive `light` / `dark` / `system` UI theme, `prefers-reduced-motion` support, and keyboard command palette (`Ctrl/Cmd+K`).
