# Phase 7 Verification Report — Failure Analysis & Quality Intelligence

## Summary

| Area | Classification | Evidence |
|------|----------------|----------|
| Failure Analysis Agent (deterministic + optional AI) | PASS | `failure_engine.py`, activity persistence |
| Quality Intelligence Agent (measured metrics) | PASS | `quality_engine.py`, DB metrics rows |
| Temporal orchestration | PASS | `IntelligencePipelineWorkflow`, `TestExecutionWorkflow` chain |
| PostgreSQL persistence | PASS | Migration `20261223_0009` |
| REST API | PASS | `intelligence_routes.py`, API tests |
| Frontend pages | PASS | Failure + Quality pages, typecheck |
| Regression Phases 2–6 | PASS | 68 pytest, vitest + tsc |
| Live OpenAI verification | NOT RUN | `STP_AI_PROVIDER=none` in tests |
| Screenshot/trace AI vision | PARTIAL | Evidence refs stored; no image model parsing |

## Implemented capabilities

### Agent 7 — Failure Analysis
- Loads **real** `test_results` and `execution_artifacts` for an execution run.
- Deterministic classification (timeout, auth, environment, automation, application hypothesis, insufficient evidence).
- Duplicate grouping by normalized failure signature.
- Optional OpenAI structured enhancement when configured (falls back to deterministic-only).
- Findings persisted with stable IDs, confidence, review status, evidence refs, `is_confirmed_defect` only when category + confidence + status warrant it.

### Agent 8 — Quality Intelligence
- Metrics computed from persisted requirements, mappings, automation artifacts, execution runs, and findings.
- Missing data → `completeness=0` and **no fabricated numeric values**.
- Optional AI narrative/recommendations when provider configured; rule-based recommendation when executions failed and AI off.
- `overall_score` = average of measured metrics with numeric values (transparent, not a hidden gate).

## Data flow

```
TestExecutionWorkflow completes
  → provision_intelligence_pipeline (DB rows)
  → run_intelligence_pipeline
      → Failure findings persisted
      → Quality metrics + recommendations persisted
  → API GET failure-analyses / quality-assessments
  → Frontend pages
```

Manual re-run: `POST .../intelligence/analyze` with `execution_run_id` starts `IntelligencePipelineWorkflow`.

## Database

- Migration: `services/api/migrations/versions/20261223_0009_phase7_intelligence.py`
- Tables: `failure_analysis_runs`, `failure_findings`, `quality_assessment_runs`, `quality_metrics`, `quality_recommendations`, `intelligence_events`

## API endpoints (project-scoped)

| Method | Path |
|--------|------|
| POST | `/api/v1/workspaces/{ws}/projects/{proj}/intelligence/analyze` |
| GET | `.../failure-analyses` |
| GET | `.../failure-analyses/{id}` |
| PATCH | `.../failure-findings/{id}` |
| GET | `.../quality-assessments` |
| GET | `.../quality-assessments/{id}` |

## Tests executed

```text
py -3.12 -m pytest tests -q  → 68 passed
npm run typecheck (apps/web)  → pass
```

New tests: `test_failure_engine.py`, `test_quality_engine.py`, `test_phase7_contracts.py`, `tests/api/test_phase7_intelligence.py`.

## Known limitations

- No pixel-level screenshot/trace analysis (metadata + text only).
- Mid-flight cancellation of intelligence activities not implemented separately from execution cancel.
- Quality trends across multiple assessments are list-ordered but no dedicated time-series API yet.
- Phase 8 not started.