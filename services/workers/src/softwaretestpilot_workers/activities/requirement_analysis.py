from __future__ import annotations

import uuid
from datetime import UTC, datetime
from decimal import Decimal

from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from temporalio import activity

from softwaretestpilot_api.domain.requirement_enums import RequirementValidationStatus
from softwaretestpilot_api.domain.workflow_enums import (
    AgentExecutionStatus,
    WorkflowRunStatus,
    WorkflowTaskStatus,
)
from softwaretestpilot_api.infrastructure.models.entities import Project
from softwaretestpilot_api.infrastructure.models.import_entities import (
    DiscoveryFinding,
    DiscoveryJob,
    ProjectVersion,
)
from softwaretestpilot_api.infrastructure.models.requirement_entities import RequirementRecord
from softwaretestpilot_api.infrastructure.models.workflow_entities import (
    AgentExecution,
    WorkflowRun,
    WorkflowTask,
)
from softwaretestpilot_shared.agents.registry import AGENT_REGISTRY, AgentId
from softwaretestpilot_shared.agents.requirement_analyst import (
    REQUIREMENT_ANALYST_JSON_SCHEMA_HINT,
    DiscoveryContextItem,
    RequirementAnalystInput,
    RequirementAnalystOutput,
)
from softwaretestpilot_shared.agents.rule_engines import build_rule_requirements
from softwaretestpilot_shared.ai import build_ai_provider
from softwaretestpilot_shared.ai.types import (
    AIProviderError,
    ProviderNotConfiguredError,
    StructuredCompletionRequest,
)
from softwaretestpilot_workers.config import get_worker_settings
from softwaretestpilot_workers.db import get_session_factory

_SYSTEM_PROMPT = """You are the SoftwareTestPilot Requirement Analyst.
Extract testable requirements only from the supplied discovery evidence.
Use confidence "extracted" when directly supported by a cited source_reference.
Use confidence "inferred" only for careful suggestions, never as confirmed facts.
Do not invent APIs, features, or policies not grounded in the evidence.
If evidence is insufficient, list gaps in incomplete_areas rather than fabricating requirements.
Stable IDs must be unique REQ-### format."""


async def _mark_run_failed(
    session: AsyncSession, run: WorkflowRun, code: str, message: str
) -> None:
    run.status = WorkflowRunStatus.failed
    run.failure_code = code
    run.failure_message = message
    run.completed_at = datetime.now(UTC)


@activity.defn
async def run_requirement_analysis(workflow_run_id: str) -> None:
    settings = get_worker_settings()
    factory = get_session_factory()
    agent_def = AGENT_REGISTRY[AgentId.requirement_analyst]

    async with factory() as session:
        run = await session.get(WorkflowRun, uuid.UUID(workflow_run_id))
        if run is None:
            raise RuntimeError("Workflow run not found.")
        run.status = WorkflowRunStatus.running
        run.started_at = datetime.now(UTC)
        task = WorkflowTask(
            workflow_run_id=run.id,
            task_key="requirement_analyst",
            status=WorkflowTaskStatus.running,
            sequence=1,
            started_at=datetime.now(UTC),
        )
        session.add(task)
        await session.flush()

        execution = AgentExecution(
            workflow_run_id=run.id,
            workflow_task_id=task.id,
            workspace_id=run.workspace_id,
            project_id=run.project_id,
            agent_id=agent_def.agent_id.value,
            agent_version=agent_def.version,
            status=AgentExecutionStatus.running,
            input_payload={},
            correlation_id=run.correlation_id,
            started_at=datetime.now(UTC),
        )
        session.add(execution)
        await session.commit()

    try:
        async with factory() as session:
            run = await session.get(WorkflowRun, uuid.UUID(workflow_run_id))
            execution = await session.scalar(
                select(AgentExecution)
                .where(AgentExecution.workflow_run_id == run.id)
                .order_by(AgentExecution.created_at.desc())
            )
            task = (
                await session.get(WorkflowTask, execution.workflow_task_id) if execution else None
            )
            assert run and execution and task

            version = await session.get(ProjectVersion, run.project_version_id)
            project = await session.get(Project, run.project_id)
            if version is None or project is None:
                raise RuntimeError("Project version not found.")

            job = await session.scalar(
                select(DiscoveryJob).where(DiscoveryJob.project_version_id == version.id)
            )
            findings: list[DiscoveryFinding] = []
            if job:
                findings = list(
                    (
                        await session.scalars(
                            select(DiscoveryFinding).where(
                                DiscoveryFinding.discovery_job_id == job.id
                            )
                        )
                    ).all()
                )
            if not findings:
                await _mark_run_failed(
                    session,
                    run,
                    "no_discovery",
                    "Run project discovery before requirement analysis.",
                )
                execution.status = AgentExecutionStatus.failed
                execution.error_code = "no_discovery"
                execution.error_message = run.failure_message
                execution.completed_at = datetime.now(UTC)
                task.status = WorkflowTaskStatus.failed
                task.completed_at = datetime.now(UTC)
                await session.commit()
                return

            analyst_input = RequirementAnalystInput(
                project_name=project.name,
                project_version_label=version.label,
                discovery_findings=[
                    DiscoveryContextItem(
                        category=item.category.value
                        if hasattr(item.category, "value")
                        else str(item.category),
                        title=item.title,
                        value=item.value,
                        source_file=item.source_file,
                        confidence=item.confidence.value
                        if hasattr(item.confidence, "value")
                        else str(item.confidence),
                        evidence=item.evidence,
                    )
                    for item in findings
                ],
            )
            execution.input_payload = analyst_input.model_dump()
            correlation_id = run.correlation_id
            await session.commit()

        rule_based = False
        result = None
        try:
            provider = build_ai_provider(settings.ai_provider_config())
            request = StructuredCompletionRequest(
                system_prompt=_SYSTEM_PROMPT,
                user_prompt=analyst_input.model_dump_json(indent=2),
                json_schema_hint=REQUIREMENT_ANALYST_JSON_SCHEMA_HINT,
                correlation_id=correlation_id,
                timeout_seconds=settings.ai_timeout_seconds,
                max_retries=settings.ai_max_retries,
            )
            result = await provider.complete_json(request)
            try:
                output = RequirementAnalystOutput.model_validate(result.parsed_json or {})
            except ValidationError as exc:
                raise AIProviderError(
                    "agent_output_invalid",
                    f"Requirement Analyst output failed schema validation: {exc}",
                    retryable=False,
                ) from exc
        except ProviderNotConfiguredError:
            rule_based = True
            output = build_rule_requirements(analyst_input)

        async with factory() as session:
            run = await session.get(WorkflowRun, uuid.UUID(workflow_run_id))
            execution = await session.scalar(
                select(AgentExecution).where(AgentExecution.workflow_run_id == run.id)
            )
            task = (
                await session.get(WorkflowTask, execution.workflow_task_id) if execution else None
            )
            assert run and execution and task

            for item in output.requirements:
                session.add(
                    RequirementRecord(
                        workspace_id=run.workspace_id,
                        project_id=run.project_id,
                        project_version_id=run.project_version_id,
                        workflow_run_id=run.id,
                        agent_execution_id=execution.id,
                        stable_id=item.stable_id,
                        category=item.category,
                        description=item.description,
                        priority=item.priority,
                        source_reference=item.source_reference,
                        confidence=item.confidence,
                        acceptance_criteria=item.acceptance_criteria,
                        dependencies=item.dependencies,
                        ambiguities=item.ambiguities,
                        validation_status=RequirementValidationStatus(item.validation_status),
                        is_inferred=item.confidence == "inferred",
                    )
                )

            execution.status = AgentExecutionStatus.completed
            execution.output_payload = output.model_dump()
            if rule_based:
                execution.provider_name = "rule_based"
                execution.model_name = "deterministic-v1"
            elif result is not None:
                execution.provider_name = result.provider_name
                execution.model_name = result.model
                execution.provider_request_id = result.provider_request_id
                if result.usage:
                    execution.prompt_tokens = result.usage.prompt_tokens
                    execution.completion_tokens = result.usage.completion_tokens
                execution.estimated_cost_usd = (
                    Decimal(str(result.estimated_cost_usd))
                    if result.estimated_cost_usd is not None
                    else None
                )
            execution.completed_at = datetime.now(UTC)

            task.status = WorkflowTaskStatus.completed
            task.completed_at = datetime.now(UTC)
            run.status = WorkflowRunStatus.completed
            run.completed_at = datetime.now(UTC)
            await session.commit()

    except AIProviderError as exc:
        async with factory() as session:
            run = await session.get(WorkflowRun, uuid.UUID(workflow_run_id))
            if run:
                await _mark_run_failed(session, run, exc.code, exc.message)
                execution = await session.scalar(
                    select(AgentExecution).where(AgentExecution.workflow_run_id == run.id)
                )
                if execution:
                    execution.status = AgentExecutionStatus.failed
                    execution.error_code = exc.code
                    execution.error_message = exc.message
                    execution.completed_at = datetime.now(UTC)
                task = (
                    await session.get(WorkflowTask, execution.workflow_task_id)
                    if execution and execution.workflow_task_id
                    else None
                )
                if task:
                    task.status = WorkflowTaskStatus.failed
                    task.error_message = exc.message
                    task.completed_at = datetime.now(UTC)
                await session.commit()
        raise
