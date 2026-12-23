# Implementation Status

Last updated: 2026-12-22

## Implemented

- npm monorepo workspace and Python 3.12 project/tooling configuration.
- React application shell with auth-aware navigation, workspace switching, and profile menu.
- **Task 002 — Identity & workspaces:** registration, login, logout, session cookies, `/auth/me`.
- **Task 002 — Workspaces:** create/list/switch/settings/delete; members; invitations (token accept;
  dev `accept_token` when email is not configured); roles owner/admin/member/viewer.
- **Task 002 — Projects:** create, list, detail, update metadata, archive; PostgreSQL persistence.
- FastAPI `/api/v1` routers with validation, consistent errors, and audit events.
- Alembic migrations through `20261223_0003`.
- SQLAlchemy models and async session infrastructure.
- S3-compatible artifact adapter and local Silo bucket initialization.
- Temporal worker entry point and operational probe workflow.
- Docker Compose stack (PostgreSQL on `POSTGRES_HOST_PORT` default `5433`, Temporal, Silo).
- Backend integration tests (auth, tenancy, roles); frontend unit tests; Playwright e2e flows.
- **Task 003 — Import & discovery:** ZIP upload API, GitHub PAT connection, Temporal
  `ProjectImportWorkflow`, safe ZIP handling, static discovery engine, project versions/findings,
  import/progress/inventory UI.

## Intentionally not implemented

QA agents (requirement analysis, test design, automation generation), test execution against
imported apps, scoring dashboards, and Task 004+ capabilities.

## Known limitations

- Invitation emails are not sent; non-production APIs may return `accept_token` for manual testing.
- Vite proxies `/api` to `http://127.0.0.1:8001` for cookie same-origin behavior in development.
- GitHub import uses PAT connect (no OAuth app); public repos still require a connected token.
- Full import completion requires Temporal worker, Silo, and `git` on the worker host for GitHub.
- Verification evidence: `TASK_003_VERIFICATION_REPORT.md`, `TASK_002_VERIFICATION_REPORT.md`,
  `TASK_001_VERIFICATION_REPORT.md`.