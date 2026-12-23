from __future__ import annotations

import asyncio
import hashlib
import tempfile
import uuid
from datetime import UTC, datetime
from pathlib import Path

import httpx
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from temporalio.client import Client

from softwaretestpilot_api.application.errors import ApplicationError
from softwaretestpilot_api.application.workspace_service import require_membership
from softwaretestpilot_api.config import ApiSettings
from softwaretestpilot_api.domain.import_enums import (
    ArtifactRole,
    ImportSourceType,
    ImportStatus,
)
from softwaretestpilot_api.domain.permissions import PROJECT_IMPORT, has_role
from softwaretestpilot_api.infrastructure.artifacts import S3ArtifactStore
from softwaretestpilot_api.infrastructure.models.entities import User
from softwaretestpilot_api.infrastructure.models.import_entities import (
    GitHubConnection,
    ImportArtifact,
    ProjectImport,
)
from softwaretestpilot_shared.crypto_tokens import decrypt_secret, encrypt_secret
from softwaretestpilot_shared.github_urls import parse_github_repository
from softwaretestpilot_shared.zip_security import (
    ZipLimits,
    ZipSecurityError,
    is_probably_zip,
    validate_zip_structure,
)


async def assert_can_import(
    db: AsyncSession, *, workspace_id: uuid.UUID, user_id: uuid.UUID
) -> None:
    membership = await require_membership(db, workspace_id=workspace_id, user_id=user_id)
    if not has_role(membership.role, PROJECT_IMPORT):
        raise ApplicationError("forbidden", "You are not allowed to import projects.", 403)


async def start_import_workflow(
    client: Client,
    settings: ApiSettings,
    *,
    import_id: uuid.UUID,
) -> tuple[str, str]:
    workflow_id = f"project-import-{import_id}"
    handle = await client.start_workflow(
        "ProjectImportWorkflow",
        str(import_id),
        id=workflow_id,
        task_queue=settings.temporal_task_queue,
    )
    return workflow_id, handle.run_id or ""


async def create_zip_import(
    db: AsyncSession,
    settings: ApiSettings,
    temporal: Client,
    store: S3ArtifactStore,
    *,
    workspace_id: uuid.UUID,
    project_id: uuid.UUID,
    actor: User,
    filename: str,
    payload: bytes,
) -> ProjectImport:
    await assert_can_import(db, workspace_id=workspace_id, user_id=actor.id)
    if len(payload) > settings.import_max_zip_bytes:
        raise ApplicationError("file_too_large", "ZIP file exceeds the configured limit.", 413)
    if not is_probably_zip(payload[:8]):
        raise ApplicationError("invalid_archive", "Only ZIP archives are supported.", 422)

    limits = ZipLimits(
        max_archive_bytes=settings.import_max_zip_bytes,
        max_entries=settings.import_max_zip_entries,
        max_uncompressed_bytes=settings.import_max_uncompressed_bytes,
    )
    with tempfile.NamedTemporaryFile(delete=False, suffix=".zip") as temp:
        temp.write(payload)
        temp_path = temp.name
    try:
        validate_zip_structure(temp_path, limits=limits)
    except ZipSecurityError as exc:
        await asyncio.to_thread(Path(temp_path).unlink, missing_ok=True)
        raise ApplicationError(exc.code, exc.message, 422) from exc

    import_row = ProjectImport(
        workspace_id=workspace_id,
        project_id=project_id,
        created_by_user_id=actor.id,
        source_type=ImportSourceType.zip,
        source_reference=filename,
        status=ImportStatus.pending,
        progress_step="pending",
        progress_message="Import queued.",
    )
    db.add(import_row)
    await db.flush()

    key = f"workspaces/{workspace_id}/projects/{project_id}/imports/{import_row.id}/original.zip"
    digest = hashlib.sha256(payload).hexdigest()
    await store.put_bytes(key, payload, "application/zip")
    db.add(
        ImportArtifact(
            import_id=import_row.id,
            workspace_id=workspace_id,
            artifact_role=ArtifactRole.original_archive,
            s3_key=key,
            byte_size=len(payload),
            checksum_sha256=digest,
            content_type="application/zip",
        )
    )
    workflow_id, run_id = await start_import_workflow(temporal, settings, import_id=import_row.id)
    import_row.temporal_workflow_id = workflow_id
    import_row.temporal_run_id = run_id
    await asyncio.to_thread(Path(temp_path).unlink, missing_ok=True)
    return import_row


async def _fetch_github_repo_metadata(
    settings: ApiSettings, full_name: str
) -> tuple[bool, bool]:
    """Return (exists, is_private). Unauthenticated GitHub API lookup."""
    async with httpx.AsyncClient(base_url=settings.github_api_base_url, timeout=20) as client:
        response = await client.get(f"/repos/{full_name}")
    if response.status_code == 404:
        return False, False
    if response.status_code != 200:
        raise ApplicationError(
            "github_lookup_failed",
            "Unable to look up the GitHub repository.",
            502,
        )
    payload = response.json()
    return True, bool(payload.get("private", True))


async def create_github_import(
    db: AsyncSession,
    settings: ApiSettings,
    temporal: Client,
    *,
    workspace_id: uuid.UUID,
    project_id: uuid.UUID,
    actor: User,
    repository: str,
    branch: str | None,
) -> ProjectImport:
    await assert_can_import(db, workspace_id=workspace_id, user_id=actor.id)
    ref = parse_github_repository(repository, branch=branch)
    exists, is_private = await _fetch_github_repo_metadata(settings, ref.full_name)
    if not exists:
        raise ApplicationError("github_repo_not_found", "GitHub repository was not found.", 404)
    connection = await db.scalar(
        select(GitHubConnection).where(GitHubConnection.user_id == actor.id)
    )
    if is_private and connection is None:
        raise ApplicationError(
            "github_not_connected",
            "Connect GitHub with a token that can read this private repository.",
            400,
        )

    import_row = ProjectImport(
        workspace_id=workspace_id,
        project_id=project_id,
        created_by_user_id=actor.id,
        source_type=ImportSourceType.github,
        source_reference=ref.full_name,
        branch=branch,
        status=ImportStatus.pending,
        progress_step="pending",
        progress_message="GitHub import queued.",
    )
    db.add(import_row)
    await db.flush()
    workflow_id, run_id = await start_import_workflow(temporal, settings, import_id=import_row.id)
    import_row.temporal_workflow_id = workflow_id
    import_row.temporal_run_id = run_id
    return import_row


async def connect_github(
    db: AsyncSession,
    settings: ApiSettings,
    *,
    actor: User,
    access_token: str,
) -> GitHubConnection:
    headers = {
        "Authorization": f"Bearer {access_token}",
        "Accept": "application/vnd.github+json",
    }
    async with httpx.AsyncClient(base_url=settings.github_api_base_url, timeout=20) as client:
        response = await client.get("/user", headers=headers)
    if response.status_code != 200:
        raise ApplicationError("github_auth_failed", "GitHub token is invalid.", 401)
    payload = response.json()
    login = str(payload.get("login", ""))
    secret = settings.session_secret.get_secret_value()
    encrypted = encrypt_secret(secret, access_token)
    existing = await db.scalar(select(GitHubConnection).where(GitHubConnection.user_id == actor.id))
    if existing:
        existing.github_login = login
        existing.encrypted_access_token = encrypted
        existing.updated_at = datetime.now(UTC)
        return existing
    row = GitHubConnection(
        user_id=actor.id,
        github_login=login,
        encrypted_access_token=encrypted,
    )
    db.add(row)
    await db.flush()
    return row


async def list_github_repositories(
    db: AsyncSession,
    settings: ApiSettings,
    *,
    actor: User,
) -> list[dict[str, str]]:
    connection = await db.scalar(
        select(GitHubConnection).where(GitHubConnection.user_id == actor.id)
    )
    if connection is None:
        raise ApplicationError("github_not_connected", "GitHub is not connected.", 400)
    token = decrypt_secret(
        settings.session_secret.get_secret_value(),
        connection.encrypted_access_token,
    )
    headers = {"Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json"}
    async with httpx.AsyncClient(base_url=settings.github_api_base_url, timeout=30) as client:
        response = await client.get("/user/repos?per_page=100&sort=updated", headers=headers)
    if response.status_code != 200:
        raise ApplicationError("github_list_failed", "Unable to list GitHub repositories.", 502)
    repos: list[dict[str, str]] = []
    for item in response.json():
        repos.append(
            {
                "full_name": str(item.get("full_name", "")),
                "default_branch": str(item.get("default_branch", "main")),
                "private": str(item.get("private", False)),
            }
        )
    return repos


async def get_import_for_project(
    db: AsyncSession,
    *,
    workspace_id: uuid.UUID,
    project_id: uuid.UUID,
    import_id: uuid.UUID,
    user_id: uuid.UUID,
) -> ProjectImport:
    await require_membership(db, workspace_id=workspace_id, user_id=user_id)
    row = await db.scalar(
        select(ProjectImport)
        .where(ProjectImport.id == import_id)
        .where(ProjectImport.workspace_id == workspace_id)
        .where(ProjectImport.project_id == project_id)
    )
    if row is None:
        raise ApplicationError("import_not_found", "Import not found.", 404)
    return row


async def cancel_import(
    db: AsyncSession,
    temporal: Client,
    *,
    workspace_id: uuid.UUID,
    project_id: uuid.UUID,
    import_id: uuid.UUID,
    user_id: uuid.UUID,
) -> ProjectImport:
    row = await get_import_for_project(
        db,
        workspace_id=workspace_id,
        project_id=project_id,
        import_id=import_id,
        user_id=user_id,
    )
    if row.status in {ImportStatus.completed, ImportStatus.failed, ImportStatus.cancelled}:
        raise ApplicationError("import_not_active", "Import is not active.", 409)
    if row.temporal_workflow_id:
        handle = temporal.get_workflow_handle(row.temporal_workflow_id)
        await handle.signal("cancel_import")
    row.status = ImportStatus.cancelled
    row.progress_step = "cancelled"
    row.progress_message = "Cancellation requested."
    row.completed_at = datetime.now(UTC)
    return row


async def retry_import(
    db: AsyncSession,
    settings: ApiSettings,
    temporal: Client,
    *,
    workspace_id: uuid.UUID,
    project_id: uuid.UUID,
    import_id: uuid.UUID,
    user_id: uuid.UUID,
) -> ProjectImport:
    await assert_can_import(db, workspace_id=workspace_id, user_id=user_id)
    parent = await get_import_for_project(
        db,
        workspace_id=workspace_id,
        project_id=project_id,
        import_id=import_id,
        user_id=user_id,
    )
    if parent.status not in {ImportStatus.failed, ImportStatus.cancelled}:
        raise ApplicationError(
            "import_not_retriable",
            "Only failed or cancelled imports can be retried.",
            409,
        )

    new_row = ProjectImport(
        workspace_id=workspace_id,
        project_id=project_id,
        created_by_user_id=parent.created_by_user_id,
        source_type=parent.source_type,
        source_reference=parent.source_reference,
        branch=parent.branch,
        status=ImportStatus.pending,
        progress_step="pending",
        progress_message="Retry queued.",
        retry_count=parent.retry_count + 1,
        retried_from_import_id=parent.id,
    )
    db.add(new_row)
    await db.flush()

    if parent.source_type == ImportSourceType.zip:
        original = await db.scalar(
            select(ImportArtifact)
            .where(ImportArtifact.import_id == parent.id)
            .where(ImportArtifact.artifact_role == ArtifactRole.original_archive)
        )
        if original is None:
            raise ApplicationError(
                "import_retry_missing_archive",
                "Original archive is missing; upload a new ZIP instead.",
                422,
            )
        db.add(
            ImportArtifact(
                import_id=new_row.id,
                workspace_id=workspace_id,
                artifact_role=ArtifactRole.original_archive,
                s3_key=original.s3_key,
                byte_size=original.byte_size,
                checksum_sha256=original.checksum_sha256,
                content_type=original.content_type,
            )
        )
    elif parent.source_type == ImportSourceType.github:
        exists, is_private = await _fetch_github_repo_metadata(settings, parent.source_reference)
        if not exists:
            raise ApplicationError(
                "github_repo_not_found",
                "GitHub repository is no longer accessible.",
                404,
            )
        if is_private:
            connection = await db.scalar(
                select(GitHubConnection).where(GitHubConnection.user_id == user_id)
            )
            if connection is None:
                raise ApplicationError(
                    "github_not_connected",
                    "Connect GitHub before retrying a private repository import.",
                    400,
                )

    workflow_id, run_id = await start_import_workflow(temporal, settings, import_id=new_row.id)
    new_row.temporal_workflow_id = workflow_id
    new_row.temporal_run_id = run_id
    return new_row
