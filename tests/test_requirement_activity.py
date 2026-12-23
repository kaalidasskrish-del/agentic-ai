import uuid
from unittest.mock import AsyncMock, patch

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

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
from softwaretestpilot_api.infrastructure.models.requirement_entities import RequirementRecord
from softwaretestpilot_api.infrastructure.models.workflow_entities import (
    AgentExecution,
    WorkflowRun,
)
from softwaretestpilot_shared.ai.types import CompletionResult, TokenUsage
from softwaretestpilot_workers.activities.requirement_analysis import run_requirement_analysis


@pytest.mark.asyncio
async def test_requirement_activity_persists_with_mock_provider(
    session_factory: async_sessionmaker[AsyncSession],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    workspace_id = uuid.uuid4()
    project_id = uuid.uuid4()
    version_id = uuid.uuid4()
    import_id = uuid.uuid4()
    run_id = uuid.uuid4()

    async with session_factory() as session:
        from softwaretestpilot_api.infrastructure.models.entities import Project, Workspace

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
                id=run_id,
                workspace_id=workspace_id,
                project_id=project_id,
                project_version_id=version_id,
                workflow_type=WorkflowType.requirement_analysis,
                status=WorkflowRunStatus.pending,
                correlation_id="activity-test-corr",
            )
        )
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
                evidence="requires-python",
                confidence=FindingConfidence.detected,
                detection_method="manifest",
            )
        )
        await session.commit()

    mock_provider = AsyncMock()
    mock_provider.complete_json.return_value = CompletionResult(
        content="{}",
        parsed_json={
            "requirements": [
                {
                    "stable_id": "REQ-001",
                    "category": "functional",
                    "description": "Application targets Python 3.12 per manifest.",
                    "priority": "medium",
                    "source_reference": "pyproject.toml",
                    "confidence": "extracted",
                    "acceptance_criteria": ["requires-python declares 3.12"],
                    "dependencies": [],
                    "ambiguities": [],
                    "validation_status": "draft",
                }
            ],
            "analysis_notes": "mocked",
            "incomplete_areas": [],
        },
        provider_name="openai",
        model="gpt-4o-mini",
        provider_request_id="mock-1",
        usage=TokenUsage(prompt_tokens=10, completion_tokens=20, total_tokens=30),
        estimated_cost_usd=0.0001,
    )

    monkeypatch.setenv("STP_AI_PROVIDER", "openai")
    monkeypatch.setenv("STP_OPENAI_API_KEY", "test-key")
    from softwaretestpilot_workers.config import get_worker_settings

    get_worker_settings.cache_clear()

    with (
        patch(
            "softwaretestpilot_workers.activities.requirement_analysis.build_ai_provider",
            return_value=mock_provider,
        ),
        patch(
            "softwaretestpilot_workers.activities.requirement_analysis.get_session_factory",
            return_value=session_factory,
        ),
        patch(
            "softwaretestpilot_workers.activities.requirement_analysis.get_worker_settings",
            side_effect=get_worker_settings,
        ),
    ):
        await run_requirement_analysis(str(run_id))

    async with session_factory() as session:
        run = await session.get(WorkflowRun, run_id)
        assert run is not None
        assert run.status == WorkflowRunStatus.completed
        reqs = list(
            (
                await session.scalars(
                    select(RequirementRecord).where(RequirementRecord.workflow_run_id == run_id)
                )
            ).all()
        )
        assert len(reqs) == 1
        assert reqs[0].source_reference == "pyproject.toml"
        assert reqs[0].is_inferred is False
        execution = await session.scalar(
            select(AgentExecution).where(AgentExecution.workflow_run_id == run_id)
        )
        assert execution is not None
        assert execution.prompt_tokens == 10
