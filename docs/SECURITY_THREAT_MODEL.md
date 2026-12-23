# Security Threat Model

## Protected assets

Customer source and test data, credentials, provider prompts and responses, execution artifacts,
workflow decisions, audit records, and service availability are protected assets.

## Trust boundaries

1. Browser to public API: untrusted network and user input.
2. API/worker to PostgreSQL, Temporal, and S3: authenticated service boundary.
3. Worker to AI provider: external processor receiving deliberately minimized context.
4. Control plane to execution plane: highest-risk boundary carrying references to customer code.
5. Execution container to network and host: hostile-code boundary.

Local Compose uses shared developer credentials and is not a production security model.

## Primary threats and controls

- **Malicious imported code:** never execute in the API or general workflow worker. Use
  short-lived, non-root containers with read-only base filesystems, dropped capabilities, resource
  limits, seccomp/AppArmor, constrained egress, no Docker socket, and no control-plane credentials.
- **Artifact tampering or confused-deputy access:** immutable keys, content hashes, tenant-scoped
  authorization, short-lived signed URLs, encryption, and server-side access logs.
- **Prompt injection and agent overreach:** treat repository text as data, minimize tools and
  context, enforce structured outputs, and place deterministic policy checks before side effects.
- **Cross-tenant data access:** tenant identity is derived from authenticated context, applied in
  repository queries, tested explicitly, and supplemented with database row-level security where
  appropriate.
- **Secret leakage:** secrets are environment- or workload-identity supplied, redacted from logs,
  excluded from workflow payloads, and never committed. `.env.example` contains placeholders.
- **Workflow replay or duplicate side effects:** stable workflow and idempotency IDs, uniqueness
  constraints, and activity-level deduplication.
- **Dependency and image compromise:** lock dependencies, scan source and images, generate SBOMs,
  sign production images, and pin deployment images by digest.
- **Denial of service:** request limits, quotas, bounded uploads, worker concurrency controls,
  execution resource limits, timeouts, and backpressure through task queues.

## Logging and privacy

Structured logs contain event names, correlation IDs, and safe metadata. They must not include
source code, artifact contents, tokens, full prompts, authorization headers, or database URLs.
Provider retention and regional handling must be configurable before customer prompts are sent.

## Task 002 controls (implemented)

- **Authentication:** Argon2 password hashing; HttpOnly session cookies; server-side session
  revocation and expiry; no credential fields in JSON responses.
- **Authorization:** Workspace roles (`owner`, `admin`, `member`, `viewer`) checked in services;
  project access requires matching workspace membership and IDs.
- **Tenant isolation:** Repository queries scoped by authenticated membership; cross-tenant access
  covered by integration tests.
- **Audit:** `audit_events` records security-sensitive mutations (auth, workspace, members,
  projects).

## Task 003 controls (implemented)

- **Untrusted archives:** ZIP validation (traversal, symlinks, bombs, size limits); extraction in
  worker temp dirs; sensitive paths skipped; no execution of imported code in API.
- **GitHub SSRF:** `github.com` allowlist; blocking local/file URLs; clone only in worker subprocess.
- **Credentials:** GitHub PATs encrypted at rest; never returned in API responses or logs.
- **Tenant isolation:** Import and artifact metadata scoped by workspace/project; membership checks.

## Security work not yet implemented

Malware scanning of archives, executor sandboxing for future run phases, production KMS for secrets,
GitHub OAuth app (PAT connect only), rate limiting, and retention enforcement remain future work.
