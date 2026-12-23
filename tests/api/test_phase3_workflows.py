import uuid
from unittest.mock import AsyncMock, MagicMock

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker
from tests.api.test_task002_identity import register
from tests.conftest import unique_email

from softwaretestpilot_api.api import workflows_routes as workflows_module
from softwaretestpilot_api.config import get_settings
from softwaretestpilot_api.domain.import_enums import (
    DiscoveryJobStatus,
    FindingCategory,
    FindingConfidence,
    ImportSourceType,
    ImportStatus,
)
from softwaretestpilot_api.domain.workflow_enums import WorkflowRunStatus, WorkflowType
from softwaretestpilot_api.infrastructure.models.import_entities import (
    DiscoveryFinding,
    DiscoveryJob,
    ProjectImport,
    ProjectVersion,
)
from softwaretestpilot_api.infrastructure.models.workflow_entities import WorkflowRun
from softwaretestpilot_api.main import app


@pytest.fixture
def mock_temporal() -> MagicMock:
    client = MagicMock()
    handle = MagicMock(run_id="phase3-run-id")
    client.start_workflow = AsyncMock(return_value=handle)

    async def fake_temporal() -> MagicMock:
        return client

    app.dependency_overrides[workflows_module.get_temporal_client] = fake_temporal
    yield client
    app.dependency_overrides.pop(workflows_module.get_temporal_client, None)


async def _workspace_project(client: AsyncClient) -> tuple[dict, dict]:
    workspace = (await client.post("/api/v1/workspaces", json={"name": "Phase 3 workspace"})).json()
    project = (
        await client.post(
            f"/api/v1/workspaces/{workspace['id']}/projects",
            json={"name": "Phase 3 project"},
        )
    ).json()
    return workspace, project


async def _seed_version_with_discovery(
    session_factory: async_sessionmaker[AsyncSession],
    *,
    workspace_id: uuid.UUID,
    project_id: uuid.UUID,
) -> uuid.UUID:
    version_id = uuid.uuid4()
    import_id = uuid.uuid4()
    async with session_factory() as session:
        import_row = ProjectImport(
            id=import_id,
            workspace_id=workspace_id,
            project_id=project_id,
            source_type=ImportSourceType.zip,
            source_reference="seed.zip",
            status=ImportStatus.completed,
        )
        version = ProjectVersion(
            id=version_id,
            workspace_id=workspace_id,
            project_id=project_id,
            import_id=import_id,
            version_number=1,
            label="v1",
        )
        session.add(import_row)
        session.add(version)
        await session.flush()
        job = DiscoveryJob(
            import_id=import_id,
            project_version_id=version_id,
            status=DiscoveryJobStatus.completed,
        )
        session.add(job)
        await session.flush()
        session.add(
            DiscoveryFinding(
                discovery_job_id=job.id,
                category=FindingCategory.language,
                finding_key="language.python",
                title="Python",
                value="3.12",
                source_file="pyproject.toml",
                evidence='requires-python = ">=3.12"',
                confidence=FindingConfidence.detected,
                detection_method="manifest",
            )
        )
        await session.commit()
    return version_id


@pytest.mark.asyncio
async def test_ai_status_unconfigured(client: AsyncClient) -> None:
    get_settings.cache_clear()
    await register(client, unique_email("ai-status"))
    response = await client.get("/api/v1/ai/status")
    assert response.status_code == 200
    body = response.json()
    assert body["configured"] is False


@pytest.mark.asyncio
async def test_analyze_requires_ai_provider(
    client: AsyncClient,
    session_factory: async_sessionmaker[AsyncSession],
    mock_temporal: MagicMock,
) -> None:
    await register(client, unique_email("analyze-no-ai"))
    workspace, project = await _workspace_project(client)
    version_id = await _seed_version_with_discovery(
        session_factory,
        workspace_id=uuid.UUID(workspace["id"]),
        project_id=uuid.UUID(project["id"]),
    )
    response = await client.post(
        f"/api/v1/workspaces/{workspace['id']}/projects/{project['id']}/versions/{version_id}/requirements/analyze",
    )
    assert response.status_code == 503
    assert response.json()["error"]["code"] == "ai_not_configured"
    mock_temporal.start_workflow.assert_not_called()


@pytest.mark.asyncio
async def test_analyze_starts_workflow_when_ai_configured(
    client: AsyncClient,
    session_factory: async_sessionmaker[AsyncSession],
    mock_temporal: MagicMock,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("STP_AI_PROVIDER", "openai")
    monkeypatch.setenv("STP_OPENAI_API_KEY", "test-openai-key")
    get_settings.cache_clear()

    await register(client, unique_email("analyze-ok"))
    workspace, project = await _workspace_project(client)
    version_id = await _seed_version_with_discovery(
        session_factory,
        workspace_id=uuid.UUID(workspace["id"]),
        project_id=uuid.UUID(project["id"]),
    )
    response = await client.post(
        f"/api/v1/workspaces/{workspace['id']}/projects/{project['id']}/versions/{version_id}/requirements/analyze",
    )
    assert response.status_code == 200
    body = response.json()
    assert body["workflow_type"] == "requirement_analysis"
    assert body["status"] == "pending"
    mock_temporal.start_workflow.assert_called_once()
    args, kwargs = mock_temporal.start_workflow.call_args
    assert args[0] == "RequirementAnalysisWorkflow"


@pytest.mark.asyncio
async def test_workflow_list_workspace_isolation(
    client: AsyncClient,
    session_factory: async_sessionmaker[AsyncSession],
) -> None:
    await register(client, unique_email("wf-isolation"))
    workspace, project = await _workspace_project(client)
    other = (await client.post("/api/v1/workspaces", json={"name": "Other workspace"})).json()
    version_id = await _seed_version_with_discovery(
        session_factory,
        workspace_id=uuid.UUID(workspace["id"]),
        project_id=uuid.UUID(project["id"]),
    )
    async with session_factory() as session:
        session.add(
            WorkflowRun(
                workspace_id=uuid.UUID(workspace["id"]),
                project_id=uuid.UUID(project["id"]),
                project_version_id=version_id,
                workflow_type=WorkflowType.requirement_analysis,
                status=WorkflowRunStatus.completed,
                correlation_id="corr-a",
            )
        )
        await session.commit()

    ok = await client.get(
        f"/api/v1/workspaces/{workspace['id']}/projects/{project['id']}/workflows",
    )
    assert ok.status_code == 200
    assert len(ok.json()) == 1

    denied = await client.get(
        f"/api/v1/workspaces/{other['id']}/projects/{project['id']}/workflows",
    )
    assert denied.status_code in (403, 404)
