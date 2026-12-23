import uuid
from unittest.mock import AsyncMock, MagicMock

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker
from tests.api.test_task002_identity import register
from tests.conftest import unique_email

from softwaretestpilot_api.api.workflows_routes import get_temporal_client
from softwaretestpilot_api.domain.execution_enums import ExecutionRunStatus
from softwaretestpilot_api.domain.intelligence_enums import (
    FailureCategory,
    FindingAnalysisStatus,
    FindingSeverity,
    IntelligenceRunStatus,
)
from softwaretestpilot_api.domain.workflow_enums import WorkflowRunStatus, WorkflowType
from softwaretestpilot_api.infrastructure.models.execution_entities import (
    ExecutionRun,
)
from softwaretestpilot_api.infrastructure.models.intelligence_entities import (
    FailureAnalysisRun,
    FailureFinding,
)
from softwaretestpilot_api.infrastructure.models.workflow_entities import WorkflowRun
from softwaretestpilot_api.main import app


@pytest.fixture
def mock_temporal() -> MagicMock:
    client = MagicMock()
    handle = MagicMock(run_id="phase7-run", signal=AsyncMock())
    client.start_workflow = AsyncMock(return_value=handle)

    async def fake_temporal() -> MagicMock:
        return client

    app.dependency_overrides[get_temporal_client] = fake_temporal
    yield client
    app.dependency_overrides.pop(get_temporal_client, None)


async def _workspace_project(client: AsyncClient) -> tuple[dict, dict]:
    workspace = (
        await client.post("/api/v1/workspaces", json={"name": "Phase 7 workspace"})
    ).json()
    project = (
        await client.post(
            f"/api/v1/workspaces/{workspace['id']}/projects",
            json={"name": "Phase 7 project"},
        )
    ).json()
    return workspace, project


async def test_list_failure_analyses_empty(
    client: AsyncClient,
    mock_temporal: MagicMock,
) -> None:
    email = unique_email("p7-list")
    await register(client, email)
    workspace, project = await _workspace_project(client)
    response = await client.get(
        f"/api/v1/workspaces/{workspace['id']}/projects/{project['id']}/failure-analyses"
    )
    assert response.status_code == 200
    assert response.json() == []


async def test_get_failure_analysis_with_findings(
    client: AsyncClient,
    session_factory: async_sessionmaker[AsyncSession],
) -> None:
    email = unique_email("p7-detail")
    await register(client, email)
    workspace, project = await _workspace_project(client)
    wid = uuid.UUID(workspace["id"])
    pid = uuid.UUID(project["id"])
    version_id = uuid.uuid4()
    auto_id = uuid.uuid4()
    exec_id = uuid.uuid4()
    exec_wf_id = uuid.uuid4()
    intel_wf_id = uuid.uuid4()
    analysis_id = uuid.uuid4()
    async with session_factory() as session:
        from softwaretestpilot_api.domain.automation_enums import AutomationProjectStatus
        from softwaretestpilot_api.domain.import_enums import ImportSourceType, ImportStatus
        from softwaretestpilot_api.domain.workflow_enums import AgentExecutionStatus
        from softwaretestpilot_api.infrastructure.models.automation_entities import (
            AutomationProject,
        )
        from softwaretestpilot_api.infrastructure.models.import_entities import (
            ProjectImport,
            ProjectVersion,
        )
        from softwaretestpilot_api.infrastructure.models.workflow_entities import AgentExecution

        import_id = uuid.uuid4()
        session.add(
            ProjectImport(
                id=import_id,
                workspace_id=wid,
                project_id=pid,
                source_type=ImportSourceType.zip,
                source_reference="seed.zip",
                status=ImportStatus.completed,
            )
        )
        session.add(
            ProjectVersion(
                id=version_id,
                workspace_id=wid,
                project_id=pid,
                import_id=import_id,
                version_number=1,
                label="v1",
            )
        )
        await session.flush()
        session.add(
            WorkflowRun(
                id=exec_wf_id,
                workspace_id=wid,
                project_id=pid,
                project_version_id=version_id,
                workflow_type=WorkflowType.test_execution,
                status=WorkflowRunStatus.completed,
                correlation_id="exec-corr",
            )
        )
        session.add(
            WorkflowRun(
                id=intel_wf_id,
                workspace_id=wid,
                project_id=pid,
                project_version_id=version_id,
                workflow_type=WorkflowType.post_execution_intelligence,
                status=WorkflowRunStatus.completed,
                correlation_id="corr",
            )
        )
        agent_id = uuid.uuid4()
        session.add(
            AgentExecution(
                id=agent_id,
                workspace_id=wid,
                project_id=pid,
                workflow_run_id=exec_wf_id,
                agent_id="api_automation",
                agent_version="1.0.0",
                status=AgentExecutionStatus.completed,
                correlation_id="agent",
            )
        )
        await session.flush()
        session.add(
            AutomationProject(
                id=auto_id,
                workspace_id=wid,
                project_id=pid,
                project_version_id=version_id,
                workflow_run_id=exec_wf_id,
                agent_execution_id=agent_id,
                target_frameworks=["pytest"],
                status=AutomationProjectStatus.approved,
            )
        )
        await session.flush()
        session.add(
            ExecutionRun(
                id=exec_id,
                workspace_id=wid,
                project_id=pid,
                project_version_id=version_id,
                automation_project_id=auto_id,
                workflow_run_id=exec_wf_id,
                correlation_id="exec-corr",
                idempotency_key="k1",
                target_base_url="http://127.0.0.1:1",
                status=ExecutionRunStatus.failed,
                runner_mode="docker",
            )
        )
        session.add(
            FailureAnalysisRun(
                id=analysis_id,
                workspace_id=wid,
                project_id=pid,
                execution_run_id=exec_id,
                workflow_run_id=intel_wf_id,
                correlation_id="corr",
                status=IntelligenceRunStatus.completed,
            )
        )
        await session.flush()
        session.add(
            FailureFinding(
                finding_stable_id="FA-TEST-001",
                failure_analysis_run_id=analysis_id,
                workspace_id=wid,
                project_id=pid,
                execution_run_id=exec_id,
                test_name="test_fail",
                failure_category=FailureCategory.timeout,
                severity=FindingSeverity.high,
                root_cause_hypothesis="timeout",
                confidence_score=0.8,
                explanation="exp",
                recommended_action="act",
                analysis_status=FindingAnalysisStatus.completed,
            )
        )
        await session.commit()

    response = await client.get(
        f"/api/v1/workspaces/{workspace['id']}/projects/{project['id']}/failure-analyses/{analysis_id}"
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert len(body["findings"]) == 1
    assert body["findings"][0]["finding_stable_id"] == "FA-TEST-001"