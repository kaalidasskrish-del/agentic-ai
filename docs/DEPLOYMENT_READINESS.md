# Deployment readiness (local validation)

SoftwareTestPilot is validated for deployment **readiness** without publishing to a public cloud or incurring unapproved cost.

## Prerequisites

- Docker with `compose.yaml` services: PostgreSQL (`5433`), Temporal (`7233`), Silo (`9000`).
- Python 3.12, Node.js 20+, `.env` from `.env.example`.

## Pre-deploy checklist

1. `docker compose -f compose.yaml up -d postgres temporal silo silo-init temporal-ui`
2. `py -3.12 -m alembic upgrade head`
3. `py -3.12 -m pytest` (API, workers, shared packages)
4. `npm run test:web` and `npm run test:e2e` from repo root
5. `py -3.12 scripts/complete_product_acceptance.py` (single-repo pipeline + browser)
6. `py -3.12 scripts/verify_phase8.py http://127.0.0.1:8001` with API running

## Production configuration

- Set `STP_ENVIRONMENT=production`, `STP_COOKIE_SECURE=true`, strong `STP_SESSION_SECRET`.
- Configure `STP_AI_PROVIDER=openai` and `STP_OPENAI_API_KEY` for live agents (optional; rule-based fallback when unset).
- Set `STP_EXECUTION_RUNNER_MODE=docker` on hosts with Docker available for isolated Playwright runs.
- Tune `STP_AUTH_RATE_LIMIT_PER_MINUTE` (default `120`) for auth endpoints.

## Observability

- Liveness: `GET /api/v1/health/live`
- Readiness: `GET /api/v1/health/ready`
- Dependency health: `GET /api/v1/health`
- In-process counters: `GET /api/v1/metrics`

## Backup

Run `scripts/backup-postgres.ps1` to produce `backups/softwaretestpilot_<timestamp>.sql` via `pg_dump` inside the Compose Postgres container.

Restore verification (manual, local):

```powershell
docker compose exec -T postgres psql -U $env:POSTGRES_USER -d postgres -c "CREATE DATABASE stp_restore_test;"
Get-Content .\\backups\\<file>.sql | docker compose exec -T postgres psql -U $env:POSTGRES_USER -d stp_restore_test
```

## Known gaps for full public production

- TLS termination and managed secrets store are operator responsibilities.
- Horizontal scaling of API/workers and Temporal namespace hardening are not automated in this repository.
- Live OpenAI usage requires credentials in `.env` (see acceptance report **BLOCKED** when absent).