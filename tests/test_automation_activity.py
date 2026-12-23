import uuid
from unittest.mock import AsyncMock, patch

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker
from tests.fixtures.sample_generated_artifacts import SAMPLE_AUTOMATION_OUTPUT

from softwaretestpilot_api.domain.automation_enums import AutomationProjectStatus
from softwaretestpilot_api.domain.import_enums import ImportSourceType, ImportStatus
from softwaretestpilot_api.domain.test_enums import TestDerivation, TestReviewStatus
from softwaretestpilot_api.domain.workflow_enums import WorkflowRunStatus, WorkflowType
from softwaretestpilot_api.infrastructure.models.automation_entities import (
    AutomationArtifact,
    AutomationProject,
)
from softwaretestpilot_api.infrastructure.models.entities import Project, Workspace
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
from softwaretestpilot_shared.ai.types import CompletionResult, TokenUsage
from softwaretestpilot_workers.activities.automation_generation import run_automation_generation


@pytest.mark.asyncio
async def test_automation_generation_persists_validated_artifacts(
    session_factory: async_sessionmaker[AsyncSession],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    workspace_id = uuid.uuid4()
    project_id = uuid.uuid4()
    version_id = uuid.uuid4()
    import_id = uuid.uuid4()
    run_id = uuid.uuid4()

    async with session_factory() as session:
        session.add(Workspace(id=workspace_id, name="Ws", slug=f"ws-{workspace_id.hex[:6]}"))
        await session.flush()
        session.add(
            Project(
                id=project_id,
                workspace_id=workspace_id,
                name="App",
                slug=f"app-{project_id.hex[:6]}",
            )
        )
        await session.flush()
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
                status=WorkflowRunStatus.pending,
                correlation_id="auto-corr",
            )
        )
        await session.flush()
        design_exec = AgentExecution(
            workflow_run_id=run_id,
            workspace_id=workspace_id,
            project_id=project_id,
            agent_id="test_design",
            agent_version="1.0.0",
            status="completed",
            input_payload={},
            correlation_id="auto-corr",
        )
        session.add(design_exec)
        await session.flush()
        suite = TestSuite(
            workspace_id=workspace_id,
            project_id=project_id,
            project_version_id=version_id,
            workflow_run_id=run_id,
            agent_execution_id=design_exec.id,
            stable_id="TSU-001",
            name="Suite",
        )
        session.add(suite)
        await session.flush()
        scenario = TestScenario(
            test_suite_id=suite.id,
            workflow_run_id=run_id,
            stable_id="TSC-001",
            title="Scenario",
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
                design_execution_id=design_exec.id,
                stable_id="TC-001",
                title="Health endpoint returns 200",
                test_type="positive",
                priority="high",
                risk_level="medium",
                preconditions=[],
                steps=["GET /health"],
                expected_result="Status code is 200.",
                automation_suitability="high",
                derivation=TestDerivation.derived,
                is_inferred=False,
                ambiguous_requirement_flags=[],
                review_status=TestReviewStatus.approved,
            )
        )
        await session.commit()

    mock_provider = AsyncMock()
    mock_provider.complete_json.return_value = CompletionResult(
        content="{}",
        parsed_json=SAMPLE_AUTOMATION_OUTPUT,
        provider_name="openai",
        model="gpt-4o-mini",
        provider_request_id="mock-auto",
        usage=TokenUsage(prompt_tokens=10, completion_tokens=20, total_tokens=30),
        estimated_cost_usd=0.0001,
    )
    monkeypatch.setenv("STP_AI_PROVIDER", "openai")
    monkeypatch.setenv("STP_OPENAI_API_KEY", "test-key")
    from softwaretestpilot_workers.config import get_worker_settings

    get_worker_settings.cache_clear()
    patch_path = "softwaretestpilot_workers.activities.automation_generation"
    with (
        patch(f"{patch_path}.build_ai_provider", return_value=mock_provider),
        patch(f"{patch_path}.get_session_factory", return_value=session_factory),
    ):
        await run_automation_generation(str(run_id))

    async with session_factory() as session:
        run = await session.get(WorkflowRun, run_id)
        assert run is not None
        assert run.status == WorkflowRunStatus.waiting_approval
        project = await session.scalar(
            select(AutomationProject).where(AutomationProject.workflow_run_id == run_id)
        )
        assert project is not None
        assert project.status == AutomationProjectStatus.pending_review
        artifacts = list(
            (
                await session.scalars(
                    select(AutomationArtifact).where(
                        AutomationArtifact.automation_project_id == project.id
                    )
                )
            ).all()
        )
        assert len(artifacts) == 2