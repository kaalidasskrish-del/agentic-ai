# System Architecture

## Chosen shape

SoftwareTestPilot is a modular monolith with independently deployed process types. The API,
workflow workers, and future isolated executors share versioned contracts but do not share process
memory. This retains transactional simplicity while keeping unsafe and independently scalable work
outside the request-serving process.

## Components and relationships

1. The React web application calls the versioned FastAPI surface at `/api/v1`.
2. The API validates identity and input, persists product records through application services,
   stores large inputs in S3-compatible storage, and starts or signals Temporal workflows.
3. Temporal persists workflow event history and dispatches tasks to Python workers.
4. Workflow code owns transitions, retries, deadlines, cancellation, and human wait states.
5. Activities call deterministic application services or bounded agent runners.
6. Agent runners call an `AIProvider` contract and return output to the activity. They cannot write
   workflow state or database records.
7. Test execution activities submit artifact references and an execution specification to a
   separate container execution plane. Imported customer code never enters the API runtime.
8. Workers persist approved projections and artifact metadata to PostgreSQL; bulk logs, reports,
   screenshots, traces, and source bundles live in S3-compatible storage.

## Project import (Task 003)

1. A workspace member uploads a ZIP or requests a GitHub import on a project.
2. The API validates membership, archive safety (ZIP), or GitHub URL allowlisting; stores the
   original archive when applicable in tenant-scoped S3 keys; inserts a `project_import` row; and
   starts `ProjectImportWorkflow` on Temporal.
3. The worker activity downloads artifacts, extracts or clones into ephemeral directories (never
   running customer scripts), writes a `snapshot.tar.gz`, creates a new `project_version`, runs the
   static discovery engine, and persists findings and technology inventory rows.
4. The web app polls import status and renders version-scoped inventory views.

Imported source is untrusted: extraction and discovery are read-only; execution belongs to future
isolated executor phases.

## Data flow

`Browser -> API -> PostgreSQL/artifact store -> Temporal -> worker activity -> isolated executor`

Results return as artifact references and typed activity outputs:

`isolated executor -> artifact store -> worker -> Temporal history -> PostgreSQL projection -> API`

Identifiers, checksums, policy decisions, timestamps, and state projections are relational.
Potentially large or user-supplied bytes are objects. Database rows refer to immutable object keys
and checksums.

## Module boundaries

- `apps/web`: presentation and API client code.
- `services/api`: HTTP transport, application services, domain modules, and adapters used by API.
- `services/workers`: Temporal workflows, activities, bounded agents, and worker entry points.
- `packages/shared`: small, version-conscious cross-process contracts and operational utilities.
- `infrastructure`: deployment definitions and future execution images.
- `tests`: cross-module and service-level tests.

The shared package cannot contain business orchestration or database models. A domain module owns
its models, services, repositories, and API routes. Cross-module calls go through application
interfaces rather than importing another module's persistence internals.

## Local development

Docker Compose runs PostgreSQL (published on `POSTGRES_HOST_PORT`, default `5433`), Temporal,
Temporal UI, and an S3-compatible Silo artifact store with persistent volumes. The API, worker,
and Vite server run on the host for fast iteration. Bucket initialization runs through the AWS CLI
against the Silo endpoint. Local defaults are examples only; developers must copy `.env.example` to
`.env`.

## Deployment

Production deploys immutable web, API, worker, and executor images. Managed PostgreSQL, Temporal,
and S3 may replace local containers without changing domain interfaces. API and worker replicas
scale independently. Executor nodes use a separate network and identity with no API database
credentials. Schema migrations run as a pre-deployment job, not on application startup.
