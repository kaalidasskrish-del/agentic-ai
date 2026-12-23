# Database Design

## Ownership

PostgreSQL is the system of record for product metadata, authorization data, audit records,
configuration, and queryable projections. Temporal owns workflow event history. S3-compatible
storage owns artifact bytes. No application table duplicates Temporal as an independently writable
workflow state machine.

Each future domain module owns its SQLAlchemy models and migrations conceptually. Other modules use
the owner's application interface and may not update its tables directly. The API and trusted
workers may receive database credentials; isolated test containers never do.

## Current schema

Revision `20261222_0001` is an empty baseline. Revision `20261222_0002` introduces Task 002
entities:

| Table | Purpose |
| --- | --- |
| `users` | Accounts (`email` unique, Argon2 `password_hash`, `display_name`) |
| `sessions` | Server-side sessions (`token_hash`, `expires_at`, `revoked_at`) |
| `workspaces` | Tenant root (`name`, unique `slug`, `description`) |
| `workspace_members` | Membership (`workspace_id`, `user_id`, `role`) |
| `workspace_invitations` | Email invitations (`token_hash`, `expires_at`, `accepted_at`) |
| `projects` | Workspace-owned project records (`status`, tech metadata JSONB tags) |
| `audit_events` | Append-only security audit log (`metadata` JSONB) |

All workspace-owned rows are keyed by `workspace_id`. Project slugs are unique per workspace.
Cascading deletes remove members and projects when a workspace is deleted.

## Conventions for subsequent migrations

- UUIDv7-compatible identifiers where externally visible ordering is useful; database-generated
  surrogate IDs otherwise.
- `timestamptz` in UTC for instants.
- Explicit foreign keys, uniqueness constraints, and check constraints.
- Optimistic version columns for user-editable aggregates.
- JSONB only for provider-specific or evolving payloads; stable query fields remain typed columns.
- Append-only audit records for security-sensitive changes.
- Artifact rows contain bucket, object key, media type, byte size, checksum, retention class, and
  lifecycle state, never artifact bytes.
- Every retried workflow side effect uses a stable idempotency key and a database uniqueness
  constraint.

## Transaction boundaries

Application services own transactions. HTTP routes validate and delegate; repositories do not
silently commit. Activities must be retry-safe. Cross-system operations use a staged state or
outbox-style handoff rather than pretending PostgreSQL and S3/Temporal share a transaction.

## Migration operations

Production migrations run once as a deployment job using `alembic upgrade head`. Destructive
changes use expand/migrate/contract phases so old and new application versions can overlap.
Automatic schema creation at API startup is prohibited.
