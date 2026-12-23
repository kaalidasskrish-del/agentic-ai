import io
import uuid
import zipfile
from unittest.mock import AsyncMock, MagicMock

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import async_sessionmaker
from tests.api.test_task002_identity import PASSWORD, register
from tests.conftest import unique_email

from softwaretestpilot_api.api import imports as imports_module
from softwaretestpilot_api.application import import_service
from softwaretestpilot_api.domain.import_enums import ImportStatus
from softwaretestpilot_api.infrastructure.models.import_entities import ProjectImport
from softwaretestpilot_api.main import app


class MemoryArtifactStore:
    def __init__(self) -> None:
        self.objects: dict[str, bytes] = {}

    async def put_bytes(self, key: str, body: bytes, content_type: str) -> None:
        self.objects[key] = body


@pytest.fixture
def mock_temporal_and_s3() -> tuple[MagicMock, MemoryArtifactStore]:
    client = MagicMock()
    handle = MagicMock(run_id="test-run-id")
    client.start_workflow = AsyncMock(return_value=handle)
    client.get_workflow_handle = MagicMock(
        return_value=MagicMock(signal=AsyncMock(), cancel=AsyncMock())
    )

    store = MemoryArtifactStore()

    async def fake_temporal() -> MagicMock:
        return client

    app.dependency_overrides[imports_module.get_temporal_client] = fake_temporal
    app.dependency_overrides[imports_module.get_artifact_store] = lambda: store
    yield client, store
    app.dependency_overrides.pop(imports_module.get_temporal_client, None)
    app.dependency_overrides.pop(imports_module.get_artifact_store, None)


def _minimal_zip(entries: dict[str, str]) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        for name, text in entries.items():
            archive.writestr(name, text)
    return buffer.getvalue()


async def _workspace_and_project(client: AsyncClient) -> tuple[dict, dict]:
    workspace = (
        await client.post("/api/v1/workspaces", json={"name": "Import QA workspace"})
    ).json()
    project = (
        await client.post(
            f"/api/v1/workspaces/{workspace['id']}/projects",
            json={"name": "Import target", "description": "Task 003"},
        )
    ).json()
    return workspace, project


@pytest.mark.asyncio
async def test_viewer_cannot_upload_zip(client: AsyncClient, mock_temporal_and_s3) -> None:
    owner_email = unique_email("import-owner")
    viewer_email = unique_email("import-viewer")
    await register(client, owner_email)
    workspace, project = await _workspace_and_project(client)

    invite = await client.post(
        f"/api/v1/workspaces/{workspace['id']}/invitations",
        json={"email": viewer_email, "role": "viewer"},
    )
    token = invite.json()["accept_token"]
    await client.post("/api/v1/auth/logout")
    await register(client, viewer_email)
    await client.post("/api/v1/invitations/accept", json={"token": token})

    zip_bytes = _minimal_zip({"src/main.py": "print('hi')\n"})
    response = await client.post(
        f"/api/v1/workspaces/{workspace['id']}/projects/{project['id']}/imports/zip",
        files={"file": ("project.zip", zip_bytes, "application/zip")},
    )
    assert response.status_code == 403


@pytest.mark.asyncio
async def test_zip_upload_persists_import_and_starts_workflow(
    client: AsyncClient, mock_temporal_and_s3
) -> None:
    temporal, store = mock_temporal_and_s3
    email = unique_email("zip-uploader")
    await register(client, email)
    workspace, project = await _workspace_and_project(client)

    zip_bytes = _minimal_zip({"package.json": '{"name":"demo","version":"1.0.0"}'})
    response = await client.post(
        f"/api/v1/workspaces/{workspace['id']}/projects/{project['id']}/imports/zip",
        files={"file": ("demo.zip", zip_bytes, "application/zip")},
    )
    assert response.status_code == 201
    body = response.json()
    assert body["status"] == "pending"
    assert body["source_type"] == "zip"
    temporal.start_workflow.assert_awaited_once()

    listed = await client.get(
        f"/api/v1/workspaces/{workspace['id']}/projects/{project['id']}/imports"
    )
    assert listed.status_code == 200
    assert len(listed.json()) == 1
    assert len(store.objects) == 1


@pytest.mark.asyncio
async def test_rejects_unsafe_zip_before_storage(client: AsyncClient, mock_temporal_and_s3) -> None:
    _, store = mock_temporal_and_s3
    email = unique_email("bad-zip")
    await register(client, email)
    workspace, project = await _workspace_and_project(client)

    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr("../evil.txt", "x")
    zip_bytes = buffer.getvalue()

    response = await client.post(
        f"/api/v1/workspaces/{workspace['id']}/projects/{project['id']}/imports/zip",
        files={"file": ("evil.zip", zip_bytes, "application/zip")},
    )
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "zip_path_traversal"
    assert store.objects == {}


@pytest.mark.asyncio
async def test_cross_tenant_import_detail_denied(client: AsyncClient, mock_temporal_and_s3) -> None:
    owner_email = unique_email("owner-import")
    other_email = unique_email("other-import")
    await register(client, owner_email)
    workspace, project = await _workspace_and_project(client)

    zip_bytes = _minimal_zip({"README.md": "hello"})
    created = await client.post(
        f"/api/v1/workspaces/{workspace['id']}/projects/{project['id']}/imports/zip",
        files={"file": ("demo.zip", zip_bytes, "application/zip")},
    )
    import_id = created.json()["id"]

    await client.post("/api/v1/auth/logout")
    await register(client, other_email)
    other_workspace = (
        await client.post("/api/v1/workspaces", json={"name": "Other tenant"})
    ).json()

    wrong_workspace = await client.get(
        f"/api/v1/workspaces/{other_workspace['id']}/projects/{project['id']}/imports/{import_id}"
    )
    assert wrong_workspace.status_code == 404

    await client.post("/api/v1/auth/logout")
    await client.post(
        "/api/v1/auth/login",
        json={"email": other_email, "password": PASSWORD},
    )
    cross_project = await client.get(
        f"/api/v1/workspaces/{workspace['id']}/projects/{project['id']}/imports/{import_id}"
    )
    assert cross_project.status_code == 403


@pytest.mark.asyncio
async def test_retry_failed_zip_creates_new_import(
    client: AsyncClient,
    mock_temporal_and_s3,
    session_factory: async_sessionmaker,
) -> None:
    temporal, _store = mock_temporal_and_s3
    email = unique_email("retry-zip")
    await register(client, email)
    workspace, project = await _workspace_and_project(client)

    zip_bytes = _minimal_zip({"README.md": "retry me"})
    created = await client.post(
        f"/api/v1/workspaces/{workspace['id']}/projects/{project['id']}/imports/zip",
        files={"file": ("demo.zip", zip_bytes, "application/zip")},
    )
    assert created.status_code == 201
    import_id = created.json()["id"]

    async with session_factory() as session:
        row = await session.get(ProjectImport, uuid.UUID(import_id))
        assert row is not None
        row.status = ImportStatus.failed
        row.failure_code = "test_failure"
        row.failure_message = "Simulated failure for retry test."
        await session.commit()

    retry = await client.post(
        f"/api/v1/workspaces/{workspace['id']}/projects/{project['id']}/imports/{import_id}/retry"
    )
    assert retry.status_code == 201
    body = retry.json()
    assert body["retried_from_import_id"] == import_id
    assert body["retry_count"] == 1
    assert body["id"] != import_id
    assert temporal.start_workflow.await_count == 2

    listed = await client.get(
        f"/api/v1/workspaces/{workspace['id']}/projects/{project['id']}/imports"
    )
    assert len(listed.json()) == 2


@pytest.mark.asyncio
async def test_github_public_import_without_pat(
    client: AsyncClient, mock_temporal_and_s3, monkeypatch: pytest.MonkeyPatch
) -> None:
    temporal, _store = mock_temporal_and_s3

    async def fake_metadata(_settings, full_name: str) -> tuple[bool, bool]:
        assert full_name == "octocat/Hello-World"
        return True, False

    monkeypatch.setattr(import_service, "_fetch_github_repo_metadata", fake_metadata)

    email = unique_email("github-public")
    await register(client, email)
    workspace, project = await _workspace_and_project(client)

    response = await client.post(
        f"/api/v1/workspaces/{workspace['id']}/projects/{project['id']}/imports/github",
        json={"repository": "octocat/Hello-World"},
    )
    assert response.status_code == 201
    assert response.json()["source_type"] == "github"
    temporal.start_workflow.assert_awaited_once()


@pytest.mark.asyncio
async def test_github_private_requires_connection(
    client: AsyncClient, mock_temporal_and_s3, monkeypatch: pytest.MonkeyPatch
) -> None:
    _temporal, _store = mock_temporal_and_s3

    async def fake_metadata(_settings, _full_name: str) -> tuple[bool, bool]:
        return True, True

    monkeypatch.setattr(import_service, "_fetch_github_repo_metadata", fake_metadata)

    email = unique_email("github-private")
    await register(client, email)
    workspace, project = await _workspace_and_project(client)

    response = await client.post(
        f"/api/v1/workspaces/{workspace['id']}/projects/{project['id']}/imports/github",
        json={"repository": "acme/private-repo"},
    )
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "github_not_connected"
