# Local development (Windows)

## Prerequisites

- Python **3.12+**
- Node.js **22+**
- Docker Desktop with Compose v2
- Git

## First-time setup

```powershell
cd E:\hello
Copy-Item .env.example .env
# Edit .env — replace all change-me secrets; STP_SESSION_SECRET >= 32 chars

py -3.12 -m pip install -e ".[dev]"
npm install
npx playwright install chromium --workspace @softwaretestpilot/web
```

## Infrastructure

```powershell
docker compose up -d
py -3.12 -m alembic upgrade head
docker compose -f compose.yaml --profile execution build execution-runner
```

Or use the helper:

```powershell
.\scripts\start-local.ps1
```

## Application processes (three terminals)

| Terminal | Command |
|----------|---------|
| API | `py -3.12 -m uvicorn softwaretestpilot_api.main:app --host 127.0.0.1 --port 8001` |
| Worker | `py -3.12 -m softwaretestpilot_workers.main` |
| Web | `npm run dev:web` |

- UI: http://localhost:5173
- API docs: http://127.0.0.1:8001/api/docs
- Combined health: http://127.0.0.1:8001/api/v1/health
- Build metadata: http://127.0.0.1:8001/api/v1/meta

### Stale API on port 8001

If intelligence or execution routes return **404**, another process may be bound to `8001`. Check:

```powershell
netstat -ano | findstr ":8001"
Invoke-RestMethod http://127.0.0.1:8001/api/v1/meta
```

Stop the stale PID and start uvicorn from this repository.

## AI provider (optional)

In `.env`:

```env
STP_AI_PROVIDER=openai
STP_OPENAI_API_KEY=sk-...
```

Without keys, deterministic/rule-based paths still run; live AI acceptance is **BLOCKED**.

## Verification scripts

```powershell
py -3.12 scripts\verify_phase6_reality.py
py -3.12 scripts\verify_phase6_stack_e2e.py
py -3.12 scripts\verify_phase7_reality.py
py -3.12 scripts\complete_product_acceptance.py
.\scripts\verify-github-import.ps1
```

## Regression tests

```powershell
py -3.12 -m pytest tests -q
npm run typecheck:web
npm run test:web -- --run
```