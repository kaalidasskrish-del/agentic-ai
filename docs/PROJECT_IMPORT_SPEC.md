# Project Import Specification

## Goals

Allow workspace members to bring real source trees into SoftwareTestPilot without executing
imported code in the API process. Each successful import creates a new immutable `project_version`
with artifacts in S3-compatible storage and a persisted discovery inventory.

## Supported sources

### ZIP upload

- Content type: ZIP only (`PK` header validated).
- Limits (configurable): `STP_IMPORT_MAX_ZIP_BYTES`, `STP_IMPORT_MAX_ZIP_ENTRIES`,
  `STP_IMPORT_MAX_UNCOMPRESSED_BYTES`.
- Security: reject path traversal, symlinks, zip bombs (entry count / uncompressed totals), unsafe
  absolute paths. Skip sensitive segments (`.env`, `.git`, `node_modules`, keys, etc.) during
  extraction indexing.
- Original archive stored under tenant-scoped S3 keys; extracted tree snapshotted as `snapshot.tar.gz`.

### GitHub

- Host allowlist: `github.com` only (SSRF blocking for local/file URLs).
- Authentication: per-user encrypted personal access token (never passwords). Token validated via
  GitHub API `/user` on connect.
- Clone executed in worker subprocess (`git clone --depth 1`), optional branch, commit SHA recorded.
- Private repositories require a valid connected token.

## Lifecycle states

`pending` → `validating` → `extracting` → `discovering` → `completed` | `failed` | `cancelled`

Progress fields: `progress_step`, `progress_message` (human-readable; no fabricated percentages).

Orchestration: Temporal workflow `ProjectImportWorkflow` on `STP_TEMPORAL_TASK_QUEUE`.

## Discovery

Static inspection only (file reads and structured parsing). Findings include category, title,
value, source file, evidence snippet, confidence (`detected`, `inferred`, `unknown`, `unsupported`),
and detection method. Python API routes may be inferred via conservative regex (not executed).

## Authorization

Imports require workspace membership with import permission (owner/admin/member). All import,
version, and artifact rows are scoped by `workspace_id` and `project_id`. Cross-tenant IDs return
404/403.

## API surface

See `docs/API_CONTRACTS.md` import and GitHub sections.