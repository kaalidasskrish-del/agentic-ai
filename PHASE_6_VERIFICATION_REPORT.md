# Phase 6 Verification Report — Autonomous Test Execution Engine

**Date:** 2026-12-23  
**Migration:** `20261223_0008` (`execution_runs`, `execution_tasks`, `test_results`, `execution_events`, `execution_artifacts`)

## Summary

Phase 6 adds durable **test execution** orchestration (Temporal `TestExecutionWorkflow`), an **isolated execution runner** (Docker image + subprocess fallback for CI), real **pytest/httpx** API runs, Playwright runner support in the execution image, **PostgreSQL persistence**, **Silo evidence** uploads, REST APIs, and a **Executions** UI integrated with the project hub.

## Runner architecture

| Layer | Responsibility |
|--------|----------------|
| API | Start/list/cancel/rerun executions; idempotency per workspace key |
| Temporal `TestExecutionWorkflow` | Cancellation signal, activity retries, timeout |
| Activity `run_test_execution` | Approval gate, bundle approved artifacts, launch runner, persist results |
| `softwaretestpilot_execution_runner` | Runs **outside** API/worker process (subprocess child or Docker container) |
| Silo | Binary evidence (pytest JUnit, logs, traces, environment metadata) |

**Docker security (production):** `services/execution-runner/Dockerfile` — non-root user `1000`, read-only root FS with `/tmp` tmpfs, memory/CPU limits via `docker run`, optional network allowlist (`STP_EXECUTION_NETWORK_ALLOWLIST`). Compose service `execution-runner` profile `execution` builds `softwaretestpilot/execution-runner:local`.

**Settings:** `STP_EXECUTION_RUNNER_MODE` (`docker` | `subprocess`), `STP_EXECUTION_DOCKER_IMAGE`, timeout, memory, CPU.

## Approval enforcement

- Execution refuses runs unless `AutomationProject.status == approved`.
- Only artifacts with `approval_status == approved` are bundled.
- Draft/rejected artifacts are never executed.

## Automated tests (real vs mocked)

| Test | Evidence |
|------|-----------|
| `tests/test_execution_runner_integration.py` | **Real** disposable FastAPI on ephemeral port; **real** pytest via subprocess runner; HTTP GET `/health` |
| `tests/test_execution_redaction.py` | Secret redaction unit test |
| `tests/api/test_phase6_execution.py` | API authorization + workflow start (Temporal mocked) |
| Full suite | **58 passed** (`py -3.12 -m pytest`) |

## Sample real execution (integration test)

- Target: disposable `tests/fixtures/acceptance/python-fastapi` (`/health` → `{"status":"ok"}`).
- Artifact: `SAMPLE_PYTEST_API` using `STP_TARGET_BASE_URL`.
- Runner mode: `subprocess` (worker never executes pytest inline).
- Outcome: `RunnerResultBundle.status == completed`, pytest case **passed**.

## Silo evidence references

Activity uploads keys:

`workspaces/{workspace_id}/executions/{execution_run_id}/tasks/{task_id}/…`

Plus `environment.json` at run level. Signed download URLs exposed in API when Silo is reachable.

## Known limitations

1. **Playwright in CI/dev:** Runner implements `npx playwright test`, but the default integration proof is **API pytest**. Full browser proof requires building the execution-runner image (`docker compose --profile execution build execution-runner`) and Node/Playwright deps in that image; not executed in default pytest job without Docker + image build.
2. **Subprocess mode** is intended for **automated tests only**; production should use `STP_EXECUTION_RUNNER_MODE=docker`.
3. **Cancellation** signals the workflow; a running Docker container may continue until the activity timeout unless enhanced with explicit `docker kill` (future hardening).
4. **Temporal E2E** for execution workflow not run in this report (same pattern as Phase 3 — requires live Temporal worker + stack).

## Frontend

- Route: `/w/:workspaceId/projects/:projectId/executions`
- Uses persisted execution list/detail from API (not simulated PASS).

## Regression

Phases 2–5 tests remain green in the **58-test** full suite run on 2026-12-23.