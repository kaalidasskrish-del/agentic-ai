import uuid
from unittest.mock import AsyncMock, MagicMock

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker
from tests.api.test_task002_identity import register
from tests.conftest import unique_email

from softwaretestpilot_api.api import test_engineering_routes as te_module
from softwaretestpilot_api.config import get_settings
from softwaretestpilot_api.domain.workflow_enums import WorkflowType
from softwaretestpilot_api.infrastructure.models.requirement_entities import RequirementRecord
from softwaretestpilot_api.infrastructure.models.workflow_entities import WorkflowRun
from softwaretestpilot_api.main import app


@pytest.fixture
def mock_temporal() -> MagicMock:
    client = MagicMock()
    handle = MagicMock(run_id="phase4-run-id", signal=AsyncMock())
    client.start_workflow = AsyncMock(return_value=handle)
    client.get_workflow_handle = MagicMock(return_value=handle)

    async def fake_temporal() -> MagicMock:
        return client

    app.dependency_overrides[te_module.get_temporal_client] = fake_temporal
    yield client
    app.dependency_overrides.pop(te_module.get_temporal_client, None)


async def _workspace_project(client: AsyncClient) -> tuple[dict, dict]:
    workspace = (
        await client.post("/api/v1/workspaces", json={"name": "Phase 4 workspace"})
    ).json()
    project = (
        await client.post(
            f"/api/v1/workspaces/{workspace['id']}/projects",
            json={"name": "Phase 4 project"},
        )
    ).json()
    return workspace, project


async def _seed_requirement(
    session_factory: async_sessionmaker[AsyncSession],
    *,
    workspace_id: uuid.UUID,
    project_id: uuid.UUID,
    version_id: uuid.UUID,
    workflow_run_id: uuid.UUID,
) -> None:
    from softwaretestpilot_api.domain.workflow_enums import WorkflowRunStatus
    from softwaretestpilot_api.infrastructure.models.workflow_entities import AgentExecution

    async with session_factory() as session:
        run = WorkflowRun(
            id=workflow_run_id,
            workspace_id=workspace_id,
            project_id=project_id,
            project_version_id=version_id,
            workflow_type=WorkflowType.requirement_analysis,
            status=WorkflowRunStatus.completed,
            correlation_id="req-corr",
        )
        session.add(run)
        await session.flush()
        execution = AgentExecution(
            workflow_run_id=run.id,
            workspace_id=workspace_id,
            project_id=project_id,
            agent_id="requirement_analyst",
            agent_version="1.0.0",
            status="completed",
            input_payload={},
            correlation_id="req-corr",
        )
        session.add(execution)
        await session.flush()
        session.add(
            RequirementRecord(
                workspace_id=workspace_id,
                project_id=project_id,
                project_version_id=version_id,
                workflow_run_id=run.id,
                agent_execution_id=execution.id,
                stable_id="REQ-001",
                category="functional",
                description="Application exposes a health endpoint returning success.",
                priority="high",
                source_reference="src/health.py",
                confidence="extracted",
                acceptance_criteria=["GET /health returns 200"],
                dependencies=[],
                ambiguities=[],
                validation_status="draft",
                is_inferred=False,
            )
        )
        await session.commit()


async def _seed_version(
    session_factory: async_sessionmaker[AsyncSession],
    *,
    workspace_id: uuid.UUID,
    project_id: uuid.UUID,
) -> uuid.UUID:
    from softwaretestpilot_api.domain.import_enums import ImportSourceType, ImportStatus
    from softwaretestpilot_api.infrastructure.models.import_entities import (
        ProjectImport,
        ProjectVersion,
    )

    version_id = uuid.uuid4()
    import_id = uuid.uuid4()
    async with session_factory() as session:
        session.add(
            ProjectImport(
                id=import_id,
                workspace_id=workspace_id,
                project_id=project_id,
                source_type=ImportSourceType.zip,
                source_reference="seed.zip",
                status=ImportStatus.completed,
            )
        )
        session.add(
            ProjectVersion(
                id=version_id,
                workspace_id=workspace_id,
                project_id=project_id,
                import_id=import_id,
                version_number=1,
                label="v1",
            )
        )
        await session.commit()
    return version_id


@pytest.mark.asyncio
async def test_generate_tests_requires_requirements(
    client: AsyncClient,
    session_factory: async_sessionmaker[AsyncSession],
    mock_temporal: MagicMock,
) -> None:
    await register(client, unique_email("phase4-no-req"))
    workspace, project = await _workspace_project(client)
    version_id = await _seed_version(
        session_factory,
        workspace_id=uuid.UUID(workspace["id"]),
        project_id=uuid.UUID(project["id"]),
    )
    response = await client.post(
        f"/api/v1/workspaces/{workspace['id']}/projects/{project['id']}/versions/{version_id}/tests/generate",
        json={"human_review_required": False},
    )
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "requirements_required"


@pytest.mark.asyncio
async def test_generate_tests_starts_temporal_workflow(
    client: AsyncClient,
    session_factory: async_sessionmaker[AsyncSession],
    mock_temporal: MagicMock,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("STP_AI_PROVIDER", "openai")
    monkeypatch.setenv("STP_OPENAI_API_KEY", "test-openai-key")
    get_settings.cache_clear()

    await register(client, unique_email("phase4-ok"))
    workspace, project = await _workspace_project(client)
    version_id = await _seed_version(
        session_factory,
        workspace_id=uuid.UUID(workspace["id"]),
        project_id=uuid.UUID(project["id"]),
    )
    await _seed_requirement(
        session_factory,
        workspace_id=uuid.UUID(workspace["id"]),
        project_id=uuid.UUID(project["id"]),
        version_id=version_id,
        workflow_run_id=uuid.uuid4(),
    )
    response = await client.post(
        f"/api/v1/workspaces/{workspace['id']}/projects/{project['id']}/versions/{version_id}/tests/generate",
        json={"human_review_required": False},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["workflow_type"] == "test_engineering"
    mock_temporal.start_workflow.assert_called_once()
    args, _kwargs = mock_temporal.start_workflow.call_args
    assert args[0] == "TestEngineeringWorkflow"