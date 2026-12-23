from __future__ import annotations

import hashlib
import shutil
import subprocess
import tarfile
import tempfile
import uuid
from datetime import UTC, datetime
from pathlib import Path

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from temporalio import activity

from softwaretestpilot_api.domain.import_enums import (
    ArtifactRole,
    DiscoveryJobStatus,
    FindingCategory,
    FindingConfidence,
    ImportSourceType,
    ImportStatus,
)
from softwaretestpilot_api.infrastructure.models.import_entities import (
    DiscoveryFinding,
    DiscoveryJob,
    GitHubConnection,
    ImportArtifact,
    ProjectImport,
    ProjectVersion,
    TechnologyInventoryItem,
)
from softwaretestpilot_shared.crypto_tokens import decrypt_secret
from softwaretestpilot_shared.discovery.engine import (
    discover_project_tree,
    scan_python_api_routes,
)
from softwaretestpilot_shared.github_urls import GitHubRepoRef, parse_github_repository
from softwaretestpilot_shared.zip_security import ZipLimits, ZipSecurityError, safe_extract_zip
from softwaretestpilot_workers.artifacts import get_artifact_store
from softwaretestpilot_workers.config import get_worker_settings
from softwaretestpilot_workers.db import get_session_factory


async def _get_import(session: AsyncSession, import_id: uuid.UUID) -> ProjectImport:
    row = await session.get(ProjectImport, import_id)
    if row is None:
        raise RuntimeError("Import not found.")
    return row


async def _set_status(
    session: AsyncSession,
    row: ProjectImport,
    *,
    status: ImportStatus,
    step: str,
    message: str,
) -> None:
    row.status = status
    row.progress_step = step
    row.progress_message = message
    if status == ImportStatus.validating and row.started_at is None:
        row.started_at = datetime.now(UTC)
    if status in {ImportStatus.completed, ImportStatus.failed, ImportStatus.cancelled}:
        row.completed_at = datetime.now(UTC)


@activity.defn
async def mark_import_cancelled(import_id: str) -> None:
    factory = get_session_factory()
    async with factory() as session:
        row = await _get_import(session, uuid.UUID(import_id))
        await _set_status(
            session,
            row,
            status=ImportStatus.cancelled,
            step="cancelled",
            message="Import cancelled by user.",
        )
        await session.commit()


@activity.defn
async def mark_import_failed(import_id: str, code: str, message: str) -> None:
    factory = get_session_factory()
    async with factory() as session:
        row = await _get_import(session, uuid.UUID(import_id))
        row.failure_code = code
        row.failure_message = message
        await _set_status(session, row, status=ImportStatus.failed, step="failed", message=message)
        await session.commit()


@activity.defn
async def run_project_import(import_id: str) -> None:
    settings = get_worker_settings()
    limits = ZipLimits(
        max_archive_bytes=settings.import_max_zip_bytes,
        max_entries=settings.import_max_zip_entries,
        max_uncompressed_bytes=settings.import_max_uncompressed_bytes,
    )
    factory = get_session_factory()
    store = get_artifact_store()

    async with factory() as session:
        row = await _get_import(session, uuid.UUID(import_id))
        await _set_status(
            session,
            row,
            status=ImportStatus.validating,
            step="validating",
            message="Validating import source.",
        )
        await session.commit()

    workdir = Path(tempfile.mkdtemp(prefix="stp-import-"))
    try:
        async with factory() as session:
            row = await _get_import(session, uuid.UUID(import_id))
            if row.status == ImportStatus.cancelled:
                return

            if row.source_type == ImportSourceType.zip:
                artifact = await session.scalar(
                    select(ImportArtifact)
                    .where(ImportArtifact.import_id == row.id)
                    .where(ImportArtifact.artifact_role == ArtifactRole.original_archive)
                )
                if artifact is None:
                    raise RuntimeError("Original archive missing.")
                zip_path = workdir / "upload.zip"
                await store.download_file(artifact.s3_key, zip_path)
                await _set_status(
                    session,
                    row,
                    status=ImportStatus.extracting,
                    step="extracting",
                    message="Extracting archive safely.",
                )
                await session.commit()
                extract_dir = workdir / "tree"
                extract_dir.mkdir()
                safe_extract_zip(str(zip_path), str(extract_dir), limits=limits)
            else:
                ref = parse_github_repository(row.source_reference, branch=row.branch)
                await _set_status(
                    session,
                    row,
                    status=ImportStatus.extracting,
                    step="extracting",
                    message=f"Fetching repository {ref.full_name}.",
                )
                await session.commit()
                token = await _github_token_for_import(session, row)
                extract_dir = workdir / "tree"
                row.commit_sha = await _git_clone(ref, extract_dir, token=token)
                await session.commit()

        async with factory() as session:
            row = await _get_import(session, uuid.UUID(import_id))
            snapshot = workdir / "snapshot.tar.gz"
            with tarfile.open(snapshot, "w:gz") as archive:
                archive.add(workdir / "tree", arcname=".")
            digest = hashlib.sha256(snapshot.read_bytes()).hexdigest()
            snap_key = (
                f"workspaces/{row.workspace_id}/projects/{row.project_id}/imports/"
                f"{row.id}/snapshot.tar.gz"
            )
            await store.put_file_path(snap_key, snapshot, "application/gzip")
            session.add(
                ImportArtifact(
                    import_id=row.id,
                    workspace_id=row.workspace_id,
                    artifact_role=ArtifactRole.extracted_snapshot,
                    s3_key=snap_key,
                    byte_size=snapshot.stat().st_size,
                    checksum_sha256=digest,
                    content_type="application/gzip",
                )
            )
            version_number = (
                await session.scalar(
                    select(func.coalesce(func.max(ProjectVersion.version_number), 0)).where(
                        ProjectVersion.project_id == row.project_id
                    )
                )
                or 0
            ) + 1
            version = ProjectVersion(
                workspace_id=row.workspace_id,
                project_id=row.project_id,
                import_id=row.id,
                version_number=version_number,
                label=f"v{version_number}",
            )
            session.add(version)
            await session.flush()

            await _set_status(
                session,
                row,
                status=ImportStatus.discovering,
                step="discovering",
                message="Analyzing project files.",
            )
            job = DiscoveryJob(
                import_id=row.id,
                project_version_id=version.id,
                status=DiscoveryJobStatus.running,
                started_at=datetime.now(UTC),
            )
            session.add(job)
            await session.flush()

            records = discover_project_tree(workdir / "tree")
            records.extend(scan_python_api_routes(workdir / "tree"))
            for record in records:
                session.add(
                    DiscoveryFinding(
                        discovery_job_id=job.id,
                        category=FindingCategory(record.category),
                        finding_key=record.finding_key,
                        title=record.title,
                        value=record.value,
                        source_file=record.source_file,
                        evidence=record.evidence,
                        confidence=FindingConfidence(record.confidence),
                        detection_method=record.detection_method,
                    )
                )
                if record.category in {"framework", "language", "package_manager"}:
                    session.add(
                        TechnologyInventoryItem(
                            project_version_id=version.id,
                            category=record.category,
                            name=record.title,
                            version=record.value,
                            metadata_json={
                                "source_file": record.source_file,
                                "confidence": record.confidence,
                            },
                        )
                    )

            job.status = DiscoveryJobStatus.completed
            job.completed_at = datetime.now(UTC)
            await _set_status(
                session,
                row,
                status=ImportStatus.completed,
                step="completed",
                message="Import and discovery completed.",
            )
            await session.commit()
    except ZipSecurityError as exc:
        await mark_import_failed(import_id, exc.code, exc.message)
        raise
    except Exception as exc:
        await mark_import_failed(import_id, "import_failed", str(exc))
        raise
    finally:
        shutil.rmtree(workdir, ignore_errors=True)


async def _github_token_for_import(session: AsyncSession, row: ProjectImport) -> str | None:
    if row.created_by_user_id is None:
        return None
    connection = await session.scalar(
        select(GitHubConnection).where(GitHubConnection.user_id == row.created_by_user_id)
    )
    if connection is None:
        return None
    secret = get_worker_settings().session_secret.get_secret_value()
    return decrypt_secret(secret, connection.encrypted_access_token)


async def _git_clone(ref: GitHubRepoRef, destination: Path, *, token: str | None) -> str:
    destination.mkdir(parents=True, exist_ok=True)
    url = ref.clone_url
    if token:
        url = f"https://x-access-token:{token}@github.com/{ref.owner}/{ref.repo}.git"
    command = ["git", "clone", "--depth", "1", url, str(destination)]
    if ref.branch:
        command = [
            "git",
            "clone",
            "--depth",
            "1",
            "--branch",
            ref.branch,
            url,
            str(destination),
        ]
    completed = subprocess.run(
        command,
        check=False,
        capture_output=True,
        text=True,
        timeout=300,
    )
    if completed.returncode != 0:
        raise RuntimeError("Git repository fetch failed.")
    rev = subprocess.run(
        ["git", "-C", str(destination), "rev-parse", "HEAD"],
        check=True,
        capture_output=True,
        text=True,
        timeout=30,
    )
    return rev.stdout.strip()
