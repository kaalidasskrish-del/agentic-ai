import uuid
from unittest.mock import AsyncMock, patch

import pytest
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from softwaretestpilot_api.domain.import_enums import ImportSourceType, ImportStatus
from softwaretestpilot_api.domain.requirement_enums import RequirementValidationStatus
from softwaretestpilot_api.domain.workflow_enums import WorkflowRunStatus, WorkflowType
from softwaretestpilot_api.infrastructure.models.entities import Project, Workspace
from softwaretestpilot_api.infrastructure.models.import_entities import (
    ProjectImport,
    ProjectVersion,
)
from softwaretestpilot_api.infrastructure.models.requirement_entities import RequirementRecord
from softwaretestpilot_api.infrastructure.models.test_entities import (
    RequirementTestMapping,
    TestCaseRecord,
    TestDataset,
)
from softwaretestpilot_api.infrastructure.models.workflow_entities import (
    AgentExecution,
    WorkflowRun,
)
from softwaretestpilot_shared.ai.types import CompletionResult, TokenUsage
from softwaretestpilot_workers.activities.test_engineering import run_test_data, run_test_design


@pytest.mark.asyncio
async def test_test_design_and_data_persist_with_mock_provider(
    session_factory: async_sessionmaker[AsyncSession],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    workspace_id = uuid.uuid4()
    project_id = uuid.uuid4()
    version_id = uuid.uuid4()
    import_id = uuid.uuid4()
    run_id = uuid.uuid4()
    req_run_id = uuid.uuid4()

    async with session_factory() as session:
        session.add(Workspace(id=workspace_id, name="Ws", slug=f"ws-{workspace_id.hex[:8]}"))
        await session.flush()
        session.add(
            Project(
                id=project_id,
                workspace_id=workspace_id,
                name="Proj",
                slug=f"proj-{project_id.hex[:8]}",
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
                id=req_run_id,
                workspace_id=workspace_id,
                project_id=project_id,
                project_version_id=version_id,
                workflow_type=WorkflowType.requirement_analysis,
                status=WorkflowRunStatus.completed,
                correlation_id="req",
            )
        )
        await session.flush()
        req_exec = AgentExecution(
            workflow_run_id=req_run_id,
            workspace_id=workspace_id,
            project_id=project_id,
            agent_id="requirement_analyst",
            agent_version="1.0.0",
            status="completed",
            input_payload={},
            correlation_id="req",
        )
        session.add(req_exec)
        await session.flush()
        session.add(
            RequirementRecord(
                workspace_id=workspace_id,
                project_id=project_id,
                project_version_id=version_id,
                workflow_run_id=req_run_id,
                agent_execution_id=req_exec.id,
                stable_id="REQ-001",
                category="functional",
                description="Health endpoint returns HTTP 200 for GET /health.",
                priority="high",
                source_reference="src/health.py",
                confidence="extracted",
                acceptance_criteria=["GET /health returns 200"],
                dependencies=[],
                ambiguities=[],
                validation_status=RequirementValidationStatus.draft,
                is_inferred=False,
            )
        )
        session.add(
            WorkflowRun(
                id=run_id,
                workspace_id=workspace_id,
                project_id=project_id,
                project_version_id=version_id,
                workflow_type=WorkflowType.test_engineering,
                status=WorkflowRunStatus.pending,
                correlation_id="te-corr",
            )
        )
        await session.commit()

    design_output = {
        "suites": [{"stable_id": "TSU-001", "name": "Health", "description": ""}],
        "scenarios": [
            {
                "stable_id": "TSC-001",
                "suite_stable_id": "TSU-001",
                "title": "Health check",
                "description": "",
                "requirement_stable_ids": ["REQ-001"],
            }
        ],
        "test_cases": [
            {
                "stable_id": "TC-001",
                "scenario_stable_id": "TSC-001",
                "requirement_stable_ids": ["REQ-001"],
                "title": "GET health returns 200",
                "test_type": "positive",
                "priority": "high",
                "risk_level": "medium",
                "preconditions": ["Service is running"],
                "steps": ["Send GET /health"],
                "expected_result": "Response status is 200.",
                "automation_suitability": "high",
                "derivation": "derived",
                "ambiguous_requirement_flags": [],
            }
        ],
        "ambiguous_requirements": [],
        "analysis_notes": "mock",
    }
    data_output = {
        "datasets": [
            {
                "stable_id": "TD-001",
                "test_case_stable_id": "TC-001",
                "requirement_stable_ids": ["REQ-001"],
                "dataset_kind": "valid",
                "label": "Healthy request",
                "description": "",
                "values": [
                    {
                        "field_name": "path",
                        "value": "/health",
                        "declared_type": "string",
                        "is_synthetic": True,
                        "is_inferred": False,
                    }
                ],
                "deterministic_seed": "seed-1",
            }
        ],
        "notes": "mock",
    }

    mock_provider = AsyncMock()
    mock_provider.complete_json.side_effect = [
        CompletionResult(
            content="{}",
            parsed_json=design_output,
            provider_name="openai",
            model="gpt-4o-mini",
            provider_request_id="d1",
            usage=TokenUsage(prompt_tokens=5, completion_tokens=5, total_tokens=10),
            estimated_cost_usd=0.00001,
        ),
        CompletionResult(
            content="{}",
            parsed_json=data_output,
            provider_name="openai",
            model="gpt-4o-mini",
            provider_request_id="d2",
            usage=TokenUsage(prompt_tokens=5, completion_tokens=5, total_tokens=10),
            estimated_cost_usd=0.00001,
        ),
    ]

    monkeypatch.setenv("STP_AI_PROVIDER", "openai")
    monkeypatch.setenv("STP_OPENAI_API_KEY", "test-key")
    from softwaretestpilot_workers.config import get_worker_settings

    get_worker_settings.cache_clear()

    patch_path = "softwaretestpilot_workers.activities.test_engineering"
    with (
        patch(f"{patch_path}.build_ai_provider", return_value=mock_provider),
        patch(f"{patch_path}.get_session_factory", return_value=session_factory),
    ):
        await run_test_design(str(run_id))
        await run_test_data(str(run_id))

    async with session_factory() as session:
        cases = list(
            (
                await session.scalars(
                    select(TestCaseRecord).where(TestCaseRecord.workflow_run_id == run_id)
                )
            ).all()
        )
        assert len(cases) == 1
        mappings = await session.scalar(select(func.count()).select_from(RequirementTestMapping))
        assert mappings == 1
        datasets = list(
            (
                await session.scalars(
                    select(TestDataset).where(TestDataset.workflow_run_id == run_id)
                )
            ).all()
        )
        assert len(datasets) == 1


@pytest.mark.asyncio
async def test_test_design_idempotent_on_retry(
    session_factory: async_sessionmaker[AsyncSession],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Re-running design for the same workflow run must not duplicate stable IDs."""
    workspace_id = uuid.uuid4()
    project_id = uuid.uuid4()
    version_id = uuid.uuid4()
    import_id = uuid.uuid4()
    run_id = uuid.uuid4()

    async with session_factory() as session:
        session.add(Workspace(id=workspace_id, name="Ws2", slug=f"ws2-{workspace_id.hex[:6]}"))
        await session.flush()
        session.add(
            Project(
                id=project_id,
                workspace_id=workspace_id,
                name="P",
                slug=f"p-{project_id.hex[:6]}",
            )
        )
        await session.flush()
        session.add(
            ProjectImport(
                id=import_id,
                workspace_id=workspace_id,
                project_id=project_id,
                source_type=ImportSourceType.zip,
                source_reference="z.zip",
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
        req_exec = AgentExecution(
            workflow_run_id=uuid.uuid4(),
            workspace_id=workspace_id,
            project_id=project_id,
            agent_id="requirement_analyst",
            agent_version="1.0.0",
            status="completed",
            input_payload={},
            correlation_id="c",
        )
        session.add(
            WorkflowRun(
                id=run_id,
                workspace_id=workspace_id,
                project_id=project_id,
                project_version_id=version_id,
                workflow_type=WorkflowType.test_engineering,
                status=WorkflowRunStatus.pending,
                correlation_id="c2",
            )
        )
        await session.flush()
        req_exec.workflow_run_id = run_id
        session.add(req_exec)
        await session.flush()
        session.add(
            RequirementRecord(
                workspace_id=workspace_id,
                project_id=project_id,
                project_version_id=version_id,
                workflow_run_id=run_id,
                agent_execution_id=req_exec.id,
                stable_id="REQ-001",
                category="functional",
                description="Minimum requirement text for idempotency test.",
                priority="low",
                source_reference="a.py",
                confidence="extracted",
                acceptance_criteria=[],
                dependencies=[],
                ambiguities=[],
                validation_status=RequirementValidationStatus.draft,
                is_inferred=False,
            )
        )
        await session.commit()

    design_output = {
        "suites": [{"stable_id": "TSU-001", "name": "Suite one", "description": ""}],
        "scenarios": [
            {
                "stable_id": "TSC-001",
                "suite_stable_id": "TSU-001",
                "title": "Scenario one",
                "description": "",
                "requirement_stable_ids": ["REQ-001"],
            }
        ],
        "test_cases": [
            {
                "stable_id": "TC-001",
                "scenario_stable_id": "TSC-001",
                "requirement_stable_ids": ["REQ-001"],
                "title": "Case",
                "test_type": "positive",
                "priority": "low",
                "risk_level": "low",
                "preconditions": [],
                "steps": ["step"],
                "expected_result": "Operation succeeds as expected.",
                "automation_suitability": "medium",
                "derivation": "derived",
                "ambiguous_requirement_flags": [],
            }
        ],
        "ambiguous_requirements": [],
        "analysis_notes": "",
    }
    mock_provider = AsyncMock()
    mock_provider.complete_json.return_value = CompletionResult(
        content="{}",
        parsed_json=design_output,
        provider_name="openai",
        model="gpt-4o-mini",
        provider_request_id="x",
        usage=TokenUsage(prompt_tokens=1, completion_tokens=1, total_tokens=2),
        estimated_cost_usd=0.0,
    )
    monkeypatch.setenv("STP_AI_PROVIDER", "openai")
    monkeypatch.setenv("STP_OPENAI_API_KEY", "test-key")
    from softwaretestpilot_workers.config import get_worker_settings

    get_worker_settings.cache_clear()
    patch_path = "softwaretestpilot_workers.activities.test_engineering"
    with (
        patch(f"{patch_path}.build_ai_provider", return_value=mock_provider),
        patch(f"{patch_path}.get_session_factory", return_value=session_factory),
    ):
        await run_test_design(str(run_id))
        await run_test_design(str(run_id))

    async with session_factory() as session:
        count = await session.scalar(
            select(func.count())
            .select_from(TestCaseRecord)
            .where(TestCaseRecord.workflow_run_id == run_id)
        )
        assert count == 1
