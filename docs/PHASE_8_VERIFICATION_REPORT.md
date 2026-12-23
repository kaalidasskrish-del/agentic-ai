# Phase 8 — Production Hardening Verification

Classification keys: **PASS**, **PARTIAL**, **FAIL**, **BLOCKED**, **NOT RUN**.

## Implemented

| Item | Status | Evidence |
|------|--------|----------|
| Combined health `GET /api/v1/health` | PASS | `tests/api/test_health_meta.py` |
| Liveness / readiness | PASS | `/api/v1/health/live`, `/ready` |
| Platform metadata `GET /api/v1/meta` | PASS | `ai_configured`, `intelligence_routes` |
| Application metrics `GET /api/v1/metrics` | PASS | `tests/api/test_metrics_rate_limit.py` |
| Auth rate limiting (429) | PASS | `RateLimitMiddleware`, unit test |
| Windows startup helper | PASS | `scripts/start-local.ps1` |
| Postgres backup script | PASS | `scripts/backup-postgres.ps1` |
| Deployment readiness doc | PASS | `docs/DEPLOYMENT_READINESS.md` |
| Local development guide | PASS | `docs/LOCAL_DEVELOPMENT_WINDOWS.md` |
| Phase 8 verifier | PASS | `scripts/verify_phase8.py` |
| Complete product acceptance | PASS | `docs/evidence/acceptance/summary.json` |

## Not run / operator-owned

| Item | Status | Notes |
|------|--------|-------|
| Public cloud production deploy | NOT RUN | Readiness checklist only; no unapproved spend |
| Managed TLS / secrets vault | NOT RUN | Documented in deployment readiness |
| Load / soak testing | NOT RUN | |
| Automated backup restore in CI | PARTIAL | Manual restore steps in `DEPLOYMENT_READINESS.md` |
| External metrics backend (Prometheus) | PARTIAL | In-process counters at `/api/v1/metrics` |

## Commands (2026-12-23)

```powershell
py -3.12 -m pytest tests/api/test_health_meta.py tests/api/test_metrics_rate_limit.py -q
py -3.12 scripts/verify_phase8.py http://127.0.0.1:8001   # requires API on 8001
.\scripts\backup-postgres.ps1
py -3.12 scripts/complete_product_acceptance.py
```

## Regression

- `py -3.12 -m pytest tests` → **78 passed**
- `ruff check services packages tests scripts` → **PASS**
- `mypy` (API, workers, shared) → **PASS**