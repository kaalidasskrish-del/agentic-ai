# Infrastructure

## Local Compose stack

Root `compose.yaml` provides PostgreSQL, Temporal, Temporal UI, and an S3-compatible artifact
store for local development.

### PostgreSQL host port

The Compose PostgreSQL service publishes to `POSTGRES_HOST_PORT` (default `5433`) so it does
not conflict with an existing host PostgreSQL installation on port `5432`. Host-launched API,
worker, and Alembic processes must use `localhost:${POSTGRES_HOST_PORT}` in `STP_DATABASE_URL`.
Services inside Compose continue to use the Docker DNS name `postgres` on port `5432`.

### Temporal dynamic configuration

`temporalio/auto-setup` expects `DYNAMIC_CONFIG_FILE_PATH=config/dynamicconfig/development-sql.yaml`.
That file is provided under `infrastructure/temporal/dynamicconfig/` and bind-mounted into the
container at `/etc/temporal/config/dynamicconfig`.

### Artifact store image

Public `minio/minio` and `minio/mc` images are no longer pullable from Docker Hub (and Quay
anonymous pulls may return 401). Local development uses `pgsty/silo`, an independently
maintained S3-compatible server that honors `MINIO_ROOT_USER` and `MINIO_ROOT_PASSWORD`.

Trade-offs:

- Protocol and application configuration remain S3-compatible (`STP_S3_*`, boto3).
- Image lineage differs from upstream MinIO; production image choice should be reviewed separately.
- Bucket initialization uses the AWS CLI against the Silo endpoint instead of `minio/mc`.

Production manifests are intentionally absent until deployment targets are chosen.