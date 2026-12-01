# Changelog

All notable changes to **SentinelX** are logged in this file.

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
