# Module Requirements Specification (MRS) — SentinelX

**Document ID**: SX-MRS-001  
**Version**: 1.0  

---

## 1. Backend Module Contracts (`backend/app/modules/`)

| Module | Owned Tables | Core Responsibilities |
|---|---|---|
| `auth` | `refresh_sessions`, `password_reset_tokens` | Login, Argon2id verification, JWT issuance, refresh rotation & reuse detection, password reset, invitation acceptance |
| `organizations` | `organizations` | Organization profile, retention policy (`retention_days`), settings JSON |
| `users` | `users`, `organization_memberships`, `user_invitations` | User listing, invitations, activation/deactivation, role assignment |
| `access` | `roles`, `permissions`, `role_permissions`, `membership_roles`, `api_credentials` | RBAC definitions, permission resolution, API credential lifecycle |
| `assets` | `assets`, `asset_tags`, `asset_tag_links`, `ingestion_sources`, `source_credentials`, `source_heartbeats` | Asset CRUD, CSV import validation, source credential hashing & verification |
| `events` | `security_events`, `event_deduplication_keys`, `event_processing_status`, `event_outbox` | Batch ingestion, normalization (`normalizers/generic_json.py`), deduplication, paginated search, fixture replay |
| `detection` | `detection_rules`, `detection_rule_versions`, `event_matches`, `detection_suppressions` | Declarative JSON rule validation, single-event & windowed `group_by` evaluation, cooldown suppression, sample testing |
| `incidents` | `incidents`, `incident_events`, `incident_notes`, `incident_timeline`, `incident_assignments` | Correlation-key deduplication, validated state machine transitions, notes, timeline |
| `intelligence` | `threat_indicators`, `threat_indicator_sources`, `indicator_matches` | IOC format validation (IP/domain/URL/hash), SSRF-safe feed checks, expiry, event matching |
| `behavior` | `behavior_baselines`, `behavior_anomalies` | Rolling entity baselines, cold-start threshold, explainable anomaly scoring |
| `notifications` | `notifications`, `notification_preferences`, `notification_deliveries` | Persistent alerts, unread count, mark-read, preferences, WS broadcast |
| `audit` | `audit_logs` | Transactional service-level audit writes with secret redaction and paginated query |
| `analytics` | `saved_searches`, `report_jobs`, `report_artifacts` | Overview KPIs, MTTA/MTTR, trend buckets, saved searches, CSV report generation |
| `ws` | — | Authenticated WebSocket manager backed by Redis Pub/Sub |

## 2. Frontend Feature Modules (`frontend/src/features/`)
- `authentication`: Sign-in form and session bootstrap
- `dashboard`: KPI cards, Recharts event volume & severity charts, recent incidents
- `event-monitoring`: Server-side paginated Event Explorer, filters, saved searches, detail drawer, fixture replay
- `incidents`: Incident list, state transitions, note composer, chronological timeline
- `threat-detection`: Rule library, JSON condition editor, enable/disable, sample test runner
- `assets`: Asset inventory table, registration form, ingestion source & `X-Source-Key` generator
- `threat-intelligence`: IOC table, creation form, status review, match history
- `user-behavior`: Behavioral anomalies and entity baselines
- `notifications`, `audit`, `reports`, `settings`: Alert center, audit log viewer, CSV report exports, org/user/API key settings
