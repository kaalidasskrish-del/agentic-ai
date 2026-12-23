# Implementation Roadmap

The roadmap is ordered to establish invariants before adding autonomous or execution-heavy
features. Each task must include migrations, tests, documentation, and operational signals.

## 001 — Repository foundation (current)

Monorepo tooling, web shell, API conventions, validated configuration, database and Alembic
plumbing, Temporal worker boundary, artifact interface, local dependencies, and architecture
records.

## Recommended 002 — Identity, tenancy, and project intake

Implement authenticated principals, tenant boundaries, authorization policy, project metadata,
audit events, and safe source intake as artifact uploads. Do not execute imported content. Add the
first real database migration and an API/UI path backed by persisted data.

## 003 — Artifact lifecycle

Finalize multipart upload, checksums, malware/content scanning hooks, metadata persistence,
retention classes, signed access, and orphan cleanup.

## 004 — Test planning workflow

Add versioned Temporal contracts, explicit human review, deterministic plan validation, one AI
provider adapter, replay tests, and persisted projections. The agent remains output-only.

## 005 — Isolated execution plane

Build hardened ephemeral Docker execution, image policy, resource and egress controls, cancellation,
heartbeats, artifact capture, and Playwright/HTTPX runners. Complete a security review before using
customer code.

## 006 — Results and evidence

Normalize deterministic outcomes, evidence manifests, traceability, history, reruns, and UI
inspection without generated dashboard metrics.

## 007 — Production readiness

Workload identity, managed dependencies, observability, backup and restore, disaster recovery,
load and chaos testing, supply-chain controls, SLOs, and runbooks.
