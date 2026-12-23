# Architecture Decisions

## ADR-001: Modular monolith, separate processes

**Decision:** Keep one repository and one product database while deploying the web, API, workers,
and executors independently.

**Why:** Early distributed services would add consistency and operational cost before module
boundaries are proven. Process separation still provides scaling and security boundaries.

**Trade-off:** Modules require discipline because repository access is technically possible.
Architecture tests should enforce dependency direction as modules appear.

## ADR-002: Temporal owns orchestration

**Decision:** Temporal workflow history is authoritative for in-flight state. PostgreSQL stores
product records and query projections, not a second workflow state machine.

**Why:** Durable retries, timers, cancellation, and long human waits are orchestration concerns.

**Trade-off:** Workflow code must remain deterministic and changes require Temporal-compatible
versioning. Projection lag is possible and must be observable.

## ADR-003: Agents return values; services mutate state

**Decision:** AI providers implement a narrow completion contract. An agent runner can reason over
bounded context and return a typed result, but cannot access workflow or persistence clients.

**Why:** This makes side effects auditable, retryable, policy-gated, and testable.

**Trade-off:** More explicit activities and schemas are required than in an autonomous-agent loop.

## ADR-004: PostgreSQL for metadata, S3 for bytes

**Decision:** Relational records contain object keys and checksums; large artifacts remain in
S3-compatible storage.

**Why:** Database backups stay manageable and artifact storage can scale independently.

**Trade-off:** Writes across systems are not atomic. Workflows must use idempotent keys and cleanup
policies for orphaned objects.

## ADR-005: Async API and SQLAlchemy 2

**Decision:** FastAPI uses async SQLAlchemy sessions and asyncpg. Transactions are owned by
application-service boundaries, not route helpers or domain entities.

**Trade-off:** Blocking SDKs such as boto3 must run in a thread or be isolated behind workers.

## ADR-006: Untrusted execution is external

**Decision:** The API never imports, builds, or runs customer code. Future execution workers submit
immutable artifact references to short-lived Docker sandboxes with restricted identity, network,
resources, and filesystem.

**Trade-off:** Local setup and result transport are more complex, but process-only isolation is not
an acceptable security boundary.

## ADR-007: No speculative schema

**Decision:** The first Alembic revision is an explicit empty baseline. Tables arrive with real
use cases and invariants.

**Why:** Guessing entities now would create accidental contracts and migrations with no tested
behavior.

## ADR-008: Local S3 store uses pgsty/silo

**Decision:** Local Compose uses `pgsty/silo`, an S3-compatible server, because public
`minio/minio` and `minio/mc` images are no longer reliably pullable from Docker Hub.

**Why:** The application adapter remains boto3 against `STP_S3_*` settings. Only the local
container image changes.

**Trade-off:** Runtime image lineage differs from upstream MinIO. Production artifact storage
still targets S3-compatible APIs and must be chosen per deployment environment.

## ADR-009: Cookie sessions for browser authentication

**Decision:** The API authenticates browser clients with HttpOnly session cookies backed by
server-side `sessions` rows. Tokens are never stored in plaintext; only HMAC hashes persist.
Passwords use Argon2.

**Why:** SPA + Vite proxy keeps cookies same-origin while avoiding localStorage token exposure.
Revocation and expiry are enforced server-side.

**Trade-off:** Requires `STP_CORS_ORIGINS` with credentials enabled and CSRF awareness for
non-GET mutations (SameSite=Lax mitigates common cases). API clients outside the browser need a
different auth mechanism in a future task.
