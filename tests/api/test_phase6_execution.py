import uuid
from unittest.mock import AsyncMock, MagicMock

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker
from tests.api.test_task002_identity import register
from tests.conftest import unique_email
from tests.fixtures.sample_generated_artifacts import SAMPLE_PYTEST_API

from softwaretestpilot_api.api import execution_routes as execution_module
from softwaretestpilot_api.domain.automation_enums import (
    AutomationApprovalStatus,
    AutomationArtifactType,
    AutomationProjectStatus,
)
from softwaretestpilot_api.domain.import_enums import ImportSourceType, ImportStatus
from softwaretestpilot_api.domain.workflow_enums import (
    AgentExecutionStatus,
    WorkflowRunStatus,
    WorkflowType,
)
from softwaretestpilot_api.infrastructure.models.automation_entities import (
    AutomationArtifact,
    AutomationProject,
)
from softwaretestpilot_api.infrastructure.models.import_entities import (
    ProjectImport,
    ProjectVersion,
)
from softwaretestpilot_api.infrastructure.models.workflow_entities import (
    AgentExecution,
    WorkflowRun,
)
from softwaretestpilot_api.main import app


@pytest.fixture
def mock_temporal() -> MagicMock:
    client = MagicMock()
    handle = MagicMock(run_id="phase6-run", signal=AsyncMock())
    client.start_workflow = AsyncMock(return_value=handle)
    client.get_workflow_handle = MagicMock(return_value=handle)

    async def fake_temporal() -> MagicMock:
        return client

    app.dependency_overrides[execution_module.get_temporal_client] = fake_temporal
    yield client
    app.dependency_overrides.pop(execution_module.get_temporal_client, None)


async def _workspace_project(client: AsyncClient) -> tuple[dict, dict]:
    workspace = (
        await client.post("/api/v1/workspaces", json={"name": "Phase 6 workspace"})
    ).json()
    project = (
        await client.post(
            f"/api/v1/workspaces/{workspace['id']}/projects",
            json={"name": "Phase 6 project"},
        )
    ).json()
    return workspace, project


async def _seed_approved_automation(
    session_factory: async_sessionmaker[AsyncSession],
    *,
    workspace_id: uuid.UUID,
    project_id: uuid.UUID,
) -> tuple[uuid.UUID, uuid.UUID]:
    version_id = uuid.uuid4()
    import_id = uuid.uuid4()
    run_id = uuid.uuid4()
    agent_id = uuid.uuid4()
    automation_id = uuid.uuid4()
    artifact_id = uuid.uuid4()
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
        await session.flush()
        session.add(
            WorkflowRun(
                id=run_id,
                workspace_id=workspace_id,
                project_id=project_id,
                project_version_id=version_id,
                workflow_type=WorkflowType.automation_generation,
                status=WorkflowRunStatus.completed,
                correlation_id=f"seed-auto-{uuid.uuid4().hex[:8]}",
            )
        )
        await session.flush()
        session.add(
            AgentExecution(
                id=agent_id,
                workspace_id=workspace_id,
                project_id=project_id,
                workflow_run_id=run_id,
                agent_id="api_automation",
                agent_version="1.0.0",
                status=AgentExecutionStatus.completed,
                correlation_id="seed-agent",
            )
        )
        await session.flush()
        session.add(
            AutomationProject(
                id=automation_id,
                workspace_id=workspace_id,
                project_id=project_id,
                project_version_id=version_id,
                workflow_run_id=run_id,
                agent_execution_id=agent_id,
                target_frameworks=["pytest"],
                status=AutomationProjectStatus.approved,
            )
        )
        await session.flush()
        session.add(
            AutomationArtifact(
                id=artifact_id,
                automation_project_id=automation_id,
                workspace_id=workspace_id,
                project_id=project_id,
                workflow_run_id=run_id,
                path="tests/api/test_health.py",
                artifact_type=AutomationArtifactType.api_test,
                language="python",
                content=SAMPLE_PYTEST_API,
                version=1,
                approval_status=AutomationApprovalStatus.approved,
            )
        )
        await session.commit()
    return automation_id, version_id


async def test_start_execution_requires_approved_automation(
    client: AsyncClient,
    mock_temporal: MagicMock,
) -> None:
    email = unique_email("phase6")
    await register(client, email)
    workspace, project = await _workspace_project(client)
    response = await client.post(
        f"/api/v1/workspaces/{workspace['id']}/projects/{project['id']}/executions",
        json={
            "automation_project_id": str(uuid.uuid4()),
            "target_base_url": "http://127.0.0.1:8765",
        },
    )
    assert response.status_code == 404


async def test_start_execution_creates_run(
    client: AsyncClient,
    session_factory: async_sessionmaker[AsyncSession],
    mock_temporal: MagicMock,
) -> None:
    email = unique_email("phase6-start")
    await register(client, email)
    workspace, project = await _workspace_project(client)
    automation_id, _ = await _seed_approved_automation(
        session_factory,
        workspace_id=uuid.UUID(workspace["id"]),
        project_id=uuid.UUID(project["id"]),
    )
    response = await client.post(
        f"/api/v1/workspaces/{workspace['id']}/projects/{project['id']}/executions",
        json={
            "automation_project_id": str(automation_id),
            "target_base_url": "http://127.0.0.1:8765",
        },
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["run"]["status"] == "pending"
    assert body["run"]["runner_mode"] == "subprocess"
    mock_temporal.start_workflow.assert_awaited()