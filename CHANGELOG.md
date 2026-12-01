# Changelog

All notable changes to **SentinelX** are logged in this file.

## [0.2.1] - 2026-12-01
### Improved
- `frontend/src/components/charts/SpeedometerGauge.jsx`: Upgraded speedometer animation with smooth `pathLength` arc sweep, glowing SVG filter, graduated major/minor radial tick marks, spring-driven tapered needle physics, count-up numeric readout (`requestAnimationFrame` with `prefers-reduced-motion` support), and glassmorphic hover elevation.

## [0.2.0] - 2026-12-01
### Added
- **Glassmorphism UI**: Frosted-glass surfaces (`backdrop-filter: blur(16px)`), ambient gradient backgrounds, specular borders, and `card-glass-accent` across light/dark/system themes (`frontend/src/styles/tokens.css`, `global.css`, `AppShell.jsx`).
- **Speedometer Overview Gauges**: `SpeedometerGauge.jsx` SVG radial gauges for Threat Risk Index, Asset Health %, Incident Resolution %, and Rule Coverage %.
- **Daily Briefing API & Widgets**: Added `GET /api/v1/analytics/briefing` returning live Today's Weather (Open-Meteo with graceful fallback) and Top 10 Security & Tech News Headlines, rendered via `WeatherWidget` and `TopHeadlinesWidget` in `OverviewPage.jsx`.
- **Full Data Overview**: Integrated Category PieChart, Event Volume AreaChart, Severity BarChart, Top Noisy Assets, Recent Incidents, and Behavior Anomalies into `OverviewPage.jsx`.

## [0.1.3] - 2026-12-01
### Fixed
- `backend/app/modules/behavior/service.py`: Added `await self.db.flush()` after creating a new `BehaviorBaseline` so batched events for the same actor do not trigger duplicate insert constraint violations in PostgreSQL.
- `docker-compose.yml`: Made PostgreSQL host port configurable via `POSTGRES_PORT` (default `5437`) to avoid conflicts with local PostgreSQL on `5432`.

### Verified
- Live PostgreSQL 16 (`sentinelx-postgres` on `127.0.0.1:5437`) migrated (`alembic upgrade head`) and seeded (`python -m app.seed`).
- Live FastAPI backend (`http://127.0.0.1:8000/ready`) confirmed `database: ok` and `redis: ok`.
- Live React + Vite frontend (`http://127.0.0.1:5173/`) confirmed `HTTP 200 OK`.

## [0.1.2] - 2026-12-01
### Added
- `CHANGELOG.md` to track all project changes.
- `.agents/overview.md` providing a token-efficient architectural map for AI agents.
- Updated `README.md` documentation index.

## [0.1.1] - 2026-12-01
### Changed
- Relocated project root from `/home/user/.gemini/antigravity/scratch/sentinelx` to `/home/user/sentinelx`.

### Added
- `requirements.md`: Product, functional, security, and runtime requirements.
- `docs/product/SRS.md`: Software Requirements Specification (interfaces, roles, NFRs).
- `docs/product/MRS.md`: Module Requirements Specification (backend & frontend module contracts).
- `docs/HOW_IT_WAS_CREATED.md`: Phase-by-phase build log and architecture summary.

## [0.1.0] - 2026-12-01
### Added
- Initial full-stack SentinelX implementation (`a85d046`):
  - FastAPI modular monolith (`auth`, `organizations`, `users`, `access`, `assets`, `events`, `detection`, `incidents`, `intelligence`, `behavior`, `notifications`, `audit`, `analytics`, `ws`).
  - SQLAlchemy 2.0 async models and Alembic initial migration (`5964373c682c`).
  - React + Vite frontend with adaptive light/dark/system theme, `Ctrl/Cmd+K` command palette, Recharts dashboards, and all 11 SOC views.
  - Docker Compose stack (PostgreSQL, Redis, FastAPI, Celery worker, React, Nginx), Prometheus config, and GitHub Actions CI.
  - Automated backend (`pytest`, `ruff`) and frontend (`vitest`, `eslint`, `vite build`) verification suites.
