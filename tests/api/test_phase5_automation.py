import uuid
from unittest.mock import AsyncMock, MagicMock

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker
from tests.api.test_task002_identity import register
from tests.conftest import unique_email

from softwaretestpilot_api.api import automation_routes as auto_module
from softwaretestpilot_api.config import get_settings
from softwaretestpilot_api.domain.import_enums import ImportSourceType, ImportStatus
from softwaretestpilot_api.domain.test_enums import TestDerivation, TestReviewStatus
from softwaretestpilot_api.domain.workflow_enums import WorkflowType
from softwaretestpilot_api.infrastructure.models.import_entities import (
    ProjectImport,
    ProjectVersion,
)
from softwaretestpilot_api.infrastructure.models.test_entities import (
    TestCaseRecord,
    TestScenario,
    TestSuite,
)
from softwaretestpilot_api.infrastructure.models.workflow_entities import (
    AgentExecution,
    WorkflowRun,
)
from softwaretestpilot_api.main import app


@pytest.fixture
def mock_temporal() -> MagicMock:
    client = MagicMock()
    handle = MagicMock(run_id="phase5-run", signal=AsyncMock())
    client.start_workflow = AsyncMock(return_value=handle)
    client.get_workflow_handle = MagicMock(return_value=handle)

    async def fake_temporal() -> MagicMock:
        return client

    app.dependency_overrides[auto_module.get_temporal_client] = fake_temporal
    yield client
    app.dependency_overrides.pop(auto_module.get_temporal_client, None)


async def _workspace_project(client: AsyncClient) -> tuple[dict, dict]:
    workspace = (
        await client.post("/api/v1/workspaces", json={"name": "Phase 5 workspace"})
    ).json()
    project = (
        await client.post(
            f"/api/v1/workspaces/{workspace['id']}/projects",
            json={"name": "Phase 5 project"},
        )
    ).json()
    return workspace, project


async def _seed_version_only(
    session_factory: async_sessionmaker[AsyncSession],
    *,
    workspace_id: uuid.UUID,
    project_id: uuid.UUID,
) -> uuid.UUID:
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


async def _seed_approved_case(
    session_factory: async_sessionmaker[AsyncSession],
    *,
    workspace_id: uuid.UUID,
    project_id: uuid.UUID,
) -> uuid.UUID:
    version_id = uuid.uuid4()
    import_id = uuid.uuid4()
    run_id = uuid.uuid4()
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
                workflow_type=WorkflowType.test_engineering,
                status="completed",
                correlation_id="te",
            )
        )
        await session.flush()
        ex = AgentExecution(
            workflow_run_id=run_id,
            workspace_id=workspace_id,
            project_id=project_id,
            agent_id="test_design",
            agent_version="1.0.0",
            status="completed",
            input_payload={},
            correlation_id="te",
        )
        session.add(ex)
        await session.flush()
        suite = TestSuite(
            workspace_id=workspace_id,
            project_id=project_id,
            project_version_id=version_id,
            workflow_run_id=run_id,
            agent_execution_id=ex.id,
            stable_id="TSU-001",
            name="Suite",
        )
        session.add(suite)
        await session.flush()
        scenario = TestScenario(
            test_suite_id=suite.id,
            workflow_run_id=run_id,
            stable_id="TSC-001",
            title="Scenario one",
            requirement_stable_ids=["REQ-001"],
        )
        session.add(scenario)
        await session.flush()
        session.add(
            TestCaseRecord(
                workspace_id=workspace_id,
                project_id=project_id,
                project_version_id=version_id,
                test_suite_id=suite.id,
                test_scenario_id=scenario.id,
                workflow_run_id=run_id,
                design_execution_id=ex.id,
                stable_id="TC-001",
                title="Approved case",
                test_type="positive",
                priority="high",
                risk_level="medium",
                preconditions=[],
                steps=["step"],
                expected_result="expected outcome",
                automation_suitability="high",
                derivation=TestDerivation.derived,
                is_inferred=False,
                ambiguous_requirement_flags=[],
                review_status=TestReviewStatus.approved,
            )
        )
        await session.commit()
    return version_id


@pytest.mark.asyncio
async def test_automation_generate_requires_approved_tests(
    client: AsyncClient,
    session_factory: async_sessionmaker[AsyncSession],
    mock_temporal: MagicMock,
) -> None:
    await register(client, unique_email("p5-no-tests"))
    workspace, project = await _workspace_project(client)
    version_id = await _seed_version_only(
        session_factory,
        workspace_id=uuid.UUID(workspace["id"]),
        project_id=uuid.UUID(project["id"]),
    )
    response = await client.post(
        f"/api/v1/workspaces/{workspace['id']}/projects/{project['id']}/versions/{version_id}/automation/generate",
    )
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "approved_tests_required"


@pytest.mark.asyncio
async def test_automation_generate_starts_workflow(
    client: AsyncClient,
    session_factory: async_sessionmaker[AsyncSession],
    mock_temporal: MagicMock,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("STP_AI_PROVIDER", "openai")
    monkeypatch.setenv("STP_OPENAI_API_KEY", "test-key")
    get_settings.cache_clear()

    await register(client, unique_email("p5-ok"))
    workspace, project = await _workspace_project(client)
    version_id = await _seed_approved_case(
        session_factory,
        workspace_id=uuid.UUID(workspace["id"]),
        project_id=uuid.UUID(project["id"]),
    )
    response = await client.post(
        f"/api/v1/workspaces/{workspace['id']}/projects/{project['id']}/versions/{version_id}/automation/generate",
    )
    assert response.status_code == 200
    assert response.json()["workflow_type"] == "automation_generation"
    mock_temporal.start_workflow.assert_called_once()
    assert mock_temporal.start_workflow.call_args.args[0] == "AutomationGenerationWorkflow"