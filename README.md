# SoftwareTestPilot

SoftwareTestPilot is a software quality engineering platform: import a real project, discover it,
analyze requirements, design tests, generate automation, execute in isolated Docker runners,
investigate failures, and report quality.

Authoritative spec: `docs/MASTER_BUILD_DIRECTIVE.md`.

**Current status:** Phases 0–8 implemented. Full single-repo acceptance: `docs/COMPLETE_PRODUCT_ACCEPTANCE_REPORT.md`. Live OpenAI is optional (`STP_AI_PROVIDER=openai`); without keys, agents use labeled rule-based fallbacks. See `docs/IMPLEMENTATION_STATUS.md`.

**Windows local setup:** `docs/LOCAL_DEVELOPMENT_WINDOWS.md`

## Repository map

- `apps/web` — React, TypeScript, Vite, Tailwind CSS, and shadcn/ui application shell.
- `services/api` — FastAPI transport, application/domain boundaries, and infrastructure adapters.
- `services/workers` — Temporal workflows, bounded agent framework, and worker entry point.
- `packages/shared` — small cross-process Python contracts and operational utilities.
- `infrastructure` — deployment and isolated-execution infrastructure home.
- `docs` — product, architecture, data, orchestration, security, and delivery decisions.
- `tests` — backend and future cross-service tests.

## Prerequisites

- Node.js 22 or later and npm 10 or later.
- Python 3.12 or later.
- Docker Engine with Docker Compose v2 for PostgreSQL, Temporal, and MinIO.
- Playwright Chromium for the browser smoke test: `npx playwright install chromium`
  from `apps/web`, or `npx playwright install chromium --with-deps` on Linux CI.

## First-time setup

```powershell
Copy-Item .env.example .env
npm install
npx playwright install chromium --workspace @softwaretestpilot/web
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -e ".[dev]"
```

Replace all `change-me` values in `.env`. Required for the API: `STP_DATABASE_URL`,
`STP_SESSION_SECRET` (at least 32 characters). Compose also requires `POSTGRES_USER`,
`POSTGRES_PASSWORD`, `POSTGRES_DB`, `MINIO_ROOT_USER`, and `MINIO_ROOT_PASSWORD`. Missing
configuration fails with the environment variable name.

The editable install must expose `softwaretestpilot_api`, `softwaretestpilot_workers`,
and `softwaretestpilot_shared` without a manually configured `PYTHONPATH`.

## Start local dependencies

These commands require Docker. The latest infrastructure verification results are in
`TASK_001_VERIFICATION_REPORT.md`.

```powershell
docker compose -f compose.yaml up -d
docker compose ps
```

Compose PostgreSQL is published on `POSTGRES_HOST_PORT` (default `5433`) to avoid conflicting
with a host PostgreSQL on `5432`. Temporal listens on `7233`, Temporal UI on `8080`, and the
S3-compatible Silo store on `9000` with console on `9001`. See `infrastructure/README.md`.

Apply migrations after PostgreSQL is healthy:

```powershell
.\.venv\Scripts\Activate.ps1
alembic upgrade head
```

## Start application processes

Use separate terminals from the repository root:

```powershell
npm run dev:web
```

The Vite dev server proxies `/api` to `http://127.0.0.1:8001` so session cookies work from
`http://localhost:5173`.

```powershell
.\.venv\Scripts\Activate.ps1
uvicorn softwaretestpilot_api.main:app --reload --port 8001
```

```powershell
.\.venv\Scripts\Activate.ps1
python -m softwaretestpilot_workers.main
```

Open the web shell at `http://localhost:5173`, API docs at `http://127.0.0.1:8001/api/docs`,
health summary at `http://127.0.0.1:8001/api/v1/health`, and build metadata at `http://127.0.0.1:8001/api/v1/meta`.

If port `8000` is already occupied by another process, start the API on a free port and
do not stop the foreign process unless you have identified it.

## Checks

```powershell
npm run format:web
npm run lint:web
npm run typecheck:web
npm run test:web
npm run build:web
npm run test:e2e

.\.venv\Scripts\Activate.ps1
ruff format --check .
ruff check .
mypy
pytest
python -c "import softwaretestpilot_api, softwaretestpilot_workers, softwaretestpilot_shared"

alembic upgrade head --sql
```

Docker-dependent checks:

```powershell
docker compose config
docker compose -f compose.yaml up -d
alembic upgrade head
Invoke-RestMethod http://localhost:8000/api/v1/health/ready
python -m softwaretestpilot_workers.main
```

## Verification status

Implemented:

- Application shell, API foundation, worker boundary, shared contracts, Compose file,
  Alembic baseline, Playwright smoke test, and architecture documents.

Automated-test verified:

- Frontend format, lint, typecheck, Vitest, production build, and Playwright Chromium smoke test.
- Backend Ruff, mypy, and Pytest.
- Editable Python imports without `PYTHONPATH`.
- Offline Alembic SQL generation.
- API liveness on a free port.

Manually verified:

- Port `8000` is occupied by an unrelated `python.exe main.py` process and was left running.
- Missing `STP_DATABASE_URL` fails with the environment variable name.

Automated-test verified (including infrastructure after Task 001B):

- Compose PostgreSQL, Temporal, Silo, live Alembic, API readiness, worker connection, and S3 CRUD.
- Frontend and backend quality gates listed in `TASK_001_VERIFICATION_REPORT.md`.

Environment limitations:

- Compose PostgreSQL uses host port `5433` when local PostgreSQL owns `5432`.
- Local S3 service uses `pgsty/silo` (see ADR-008).
- Unrelated process may occupy port `8000`; use another API port if needed.

## Security posture

Local development only until Phase 8 hardening is complete. Authentication, workspace isolation,
and isolated Docker execution are implemented; see `docs/SECURITY_THREAT_MODEL.md`. Never commit
`.env` or credentials.
