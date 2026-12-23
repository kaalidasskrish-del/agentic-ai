from __future__ import annotations

import uuid
from dataclasses import asdict
from datetime import UTC, datetime
from decimal import Decimal

from pydantic import ValidationError
from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from temporalio import activity

from softwaretestpilot_api.domain.automation_enums import (
    AutomationApprovalStatus,
    AutomationArtifactType,
    AutomationProjectStatus,
)
from softwaretestpilot_api.domain.test_enums import TestReviewStatus
from softwaretestpilot_api.domain.workflow_enums import (
    AgentExecutionStatus,
    WorkflowRunStatus,
    WorkflowTaskStatus,
)
from softwaretestpilot_api.infrastructure.models.automation_entities import (
    AutomationArtifact,
    AutomationProject,
    AutomationValidationResult,
    TestCaseScriptMapping,
)
from softwaretestpilot_api.infrastructure.models.entities import Project
from softwaretestpilot_api.infrastructure.models.import_entities import (
    DiscoveryFinding,
    DiscoveryJob,
    ProjectVersion,
)
from softwaretestpilot_api.infrastructure.models.test_entities import (
    RequirementTestMapping,
    TestCaseRecord,
    TestDataset,
)
from softwaretestpilot_api.infrastructure.models.workflow_entities import (
    AgentExecution,
    WorkflowRun,
    WorkflowTask,
)
from softwaretestpilot_shared.agents.automation_generator import (
    AUTOMATION_GENERATOR_JSON_SCHEMA_HINT,
    ApprovedTestCaseItem,
    AutomationGeneratorInput,
    AutomationGeneratorOutput,
    DiscoveryEvidenceItem,
    TestDatasetBriefItem,
)
from softwaretestpilot_shared.agents.registry import AGENT_REGISTRY, AgentId
from softwaretestpilot_shared.agents.rule_engines import build_rule_automation
from softwaretestpilot_shared.ai import build_ai_provider
from softwaretestpilot_shared.ai.types import (
    AIProviderError,
    ProviderNotConfiguredError,
    StructuredCompletionRequest,
)
from softwaretestpilot_shared.automation.validation import (
    validate_artifact_syntax,
    validate_test_case_mappings,
)
from softwaretestpilot_workers.config import get_worker_settings
from softwaretestpilot_workers.db import get_session_factory

_SYSTEM_PROMPT = """You are the SoftwareTestPilot Automation Generator Agent.
Produce executable-quality automation grounded in discovery evidence and approved test cases.
Use Playwright (TypeScript) for UI and pytest/httpx for API tests when evidence supports them.
Only reference routes, endpoints, and selectors supported by discovery evidence.
If evidence is insufficient, list missing_evidence and do not fabricate endpoints or selectors.
Include config/fixtures/utilities only when needed. Map every artifact to test_case_stable_ids."""


async def _mark_run_failed(
    session: AsyncSession, run: WorkflowRun, code: str, message: str
) -> None:
    run.status = WorkflowRunStatus.failed
    run.failure_code = code
    run.failure_message = message
    run.completed_at = datetime.now(UTC)


async def _clear_draft_automation(session: AsyncSession, workflow_run_id: uuid.UUID) -> None:
    project = await session.scalar(
        select(AutomationProject).where(AutomationProject.workflow_run_id == workflow_run_id)
    )
    if project is None:
        return
    draft_artifacts = list(
        (
            await session.scalars(
                select(AutomationArtifact)
                .where(AutomationArtifact.automation_project_id == project.id)
                .where(AutomationArtifact.approval_status != AutomationApprovalStatus.approved)
            )
        ).all()
    )
    for artifact in draft_artifacts:
        await session.execute(
            delete(AutomationValidationResult).where(
                AutomationValidationResult.automation_artifact_id == artifact.id
            )
        )
        await session.execute(
            delete(TestCaseScriptMapping).where(
                TestCaseScriptMapping.automation_artifact_id == artifact.id
            )
        )
        await session.delete(artifact)
    approved_count = await session.scalar(
        select(func.count())
        .select_from(AutomationArtifact)
        .where(AutomationArtifact.automation_project_id == project.id)
        .where(AutomationArtifact.approval_status == AutomationApprovalStatus.approved)
    )
    if not approved_count:
        await session.delete(project)


@activity.defn
async def run_automation_generation(workflow_run_id: str) -> None:
    settings = get_worker_settings()
    factory = get_session_factory()
    agent_def = AGENT_REGISTRY[AgentId.api_automation]

    async with factory() as session:
        run = await session.get(WorkflowRun, uuid.UUID(workflow_run_id))
        if run is None:
            raise RuntimeError("Workflow run not found.")
        await _clear_draft_automation(session, run.id)
        run.status = WorkflowRunStatus.running
        run.started_at = datetime.now(UTC)
        task = WorkflowTask(
            workflow_run_id=run.id,
            task_key="automation_generator",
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
                .where(AgentExecution.agent_id == AgentId.api_automation.value)
                .order_by(AgentExecution.created_at.desc())
            )
            task = (
                await session.get(WorkflowTask, execution.workflow_task_id)
                if execution
                else None
            )
            assert run and execution and task

            project = await session.get(Project, run.project_id)
            version = await session.get(ProjectVersion, run.project_version_id)
            if project is None or version is None:
                raise RuntimeError("Project version not found.")

            approved_cases = list(
                (
                    await session.scalars(
                        select(TestCaseRecord)
                        .where(TestCaseRecord.project_version_id == version.id)
                        .where(TestCaseRecord.review_status == TestReviewStatus.approved)
                        .order_by(TestCaseRecord.stable_id.asc())
                    )
                ).all()
            )
            if not approved_cases:
                await _mark_run_failed(
                    session,
                    run,
                    "no_approved_tests",
                    "Approve test cases before generating automation.",
                )
                execution.status = AgentExecutionStatus.failed
                execution.error_code = "no_approved_tests"
                execution.error_message = run.failure_message
                execution.completed_at = datetime.now(UTC)
                task.status = WorkflowTaskStatus.failed
                task.completed_at = datetime.now(UTC)
                await session.commit()
                return

            findings: list[DiscoveryFinding] = []
            job = await session.scalar(
                select(DiscoveryJob).where(DiscoveryJob.project_version_id == version.id)
            )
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

            datasets = list(
                (
                    await session.scalars(
                        select(TestDataset).where(
                            TestDataset.project_version_id == version.id
                        )
                    )
                ).all()
            )
            case_reqs: dict[str, list[str]] = {}
            mappings = list(
                (
                    await session.scalars(
                        select(RequirementTestMapping).where(
                            RequirementTestMapping.test_case_id.in_(
                                [item.id for item in approved_cases]
                            )
                        )
                    )
                ).all()
            )
            for mapping in mappings:
                case_reqs.setdefault(mapping.test_case_stable_id, []).append(
                    mapping.requirement_stable_id
                )

            agent_input = AutomationGeneratorInput(
                project_name=project.name,
                project_version_label=version.label,
                discovery_evidence=[
                    DiscoveryEvidenceItem(
                        category=item.category.value
                        if hasattr(item.category, "value")
                        else str(item.category),
                        title=item.title,
                        value=item.value,
                        source_file=item.source_file,
                        evidence=item.evidence,
                    )
                    for item in findings
                ],
                approved_test_cases=[
                    ApprovedTestCaseItem(
                        stable_id=item.stable_id,
                        title=item.title,
                        test_type=item.test_type,
                        steps=list(item.steps or []),
                        expected_result=item.expected_result,
                        requirement_stable_ids=case_reqs.get(item.stable_id, []),
                    )
                    for item in approved_cases
                ],
                test_datasets=[
                    TestDatasetBriefItem(
                        test_case_stable_id=item.test_case_stable_id,
                        dataset_kind=item.dataset_kind.value
                        if hasattr(item.dataset_kind, "value")
                        else str(item.dataset_kind),
                        label=item.label,
                        payload=list(item.payload or []),
                    )
                    for item in datasets
                ],
            )
            execution.input_payload = agent_input.model_dump()
            correlation_id = run.correlation_id
            await session.commit()

        rule_based = False
        result = None
        try:
            provider = build_ai_provider(settings.ai_provider_config())
            request = StructuredCompletionRequest(
                system_prompt=_SYSTEM_PROMPT,
                user_prompt=agent_input.model_dump_json(indent=2),
                json_schema_hint=AUTOMATION_GENERATOR_JSON_SCHEMA_HINT,
                correlation_id=correlation_id,
                timeout_seconds=settings.ai_timeout_seconds,
                max_retries=settings.ai_max_retries,
            )
            result = await provider.complete_json(request)
            try:
                output = AutomationGeneratorOutput.model_validate(result.parsed_json or {})
            except ValidationError as exc:
                raise AIProviderError(
                    "agent_output_invalid",
                    f"Automation Generator output failed schema validation: {exc}",
                    retryable=False,
                ) from exc
        except ProviderNotConfiguredError:
            rule_based = True
            output = build_rule_automation(agent_input)

        path_set = {item.path for item in output.artifacts}
        validation_failed = False

        async with factory() as session:
            run = await session.get(WorkflowRun, uuid.UUID(workflow_run_id))
            execution = await session.scalar(
                select(AgentExecution)
                .where(AgentExecution.workflow_run_id == run.id)
                .where(AgentExecution.agent_id == AgentId.api_automation.value)
            )
            task = (
                await session.get(WorkflowTask, execution.workflow_task_id)
                if execution
                else None
            )
            assert run and execution and task

            case_rows = {
                item.stable_id: item
                for item in (
                    await session.scalars(
                        select(TestCaseRecord)
                        .where(TestCaseRecord.project_version_id == run.project_version_id)
                        .where(TestCaseRecord.review_status == TestReviewStatus.approved)
                    )
                ).all()
            }

            project_row = AutomationProject(
                workspace_id=run.workspace_id,
                project_id=run.project_id,
                project_version_id=run.project_version_id,
                workflow_run_id=run.id,
                agent_execution_id=execution.id,
                strategy_summary=output.strategy_summary,
                target_frameworks=output.target_frameworks,
                uncertainties=output.uncertainties + output.missing_evidence,
                status=AutomationProjectStatus.validating,
            )
            session.add(project_row)
            await session.flush()

            graph_errors: list[dict] = []
            for generated in output.artifacts:
                for dep in generated.depends_on_paths:
                    if dep not in path_set:
                        graph_errors.append(
                            {
                                "code": "missing_dependency",
                                "message": f"Missing dependency path: {dep}",
                                "path": generated.path,
                            }
                        )

            for generated in output.artifacts:
                syntax_result = validate_artifact_syntax(
                    path=generated.path,
                    language=generated.language,
                    content=generated.content,
                )
                errors = [asdict(item) for item in syntax_result.errors] + [
                    err for err in graph_errors if err.get("path") == generated.path
                ]
                warnings = [asdict(item) for item in syntax_result.warnings]
                passed = len(errors) == 0
                if not passed:
                    validation_failed = True

                artifact_row = AutomationArtifact(
                    automation_project_id=project_row.id,
                    workspace_id=run.workspace_id,
                    project_id=run.project_id,
                    workflow_run_id=run.id,
                    path=generated.path,
                    artifact_type=AutomationArtifactType(generated.artifact_type),
                    language=generated.language,
                    content=generated.content,
                    version=1,
                    approval_status=AutomationApprovalStatus.pending_review,
                    depends_on_paths=generated.depends_on_paths,
                    notes=generated.notes,
                )
                session.add(artifact_row)
                await session.flush()
                session.add(
                    AutomationValidationResult(
                        automation_artifact_id=artifact_row.id,
                        workflow_run_id=run.id,
                        passed=passed,
                        errors=errors,
                        warnings=warnings,
                    )
                )
                for case_id in generated.test_case_stable_ids:
                    case = case_rows.get(case_id)
                    if case is None:
                        continue
                    session.add(
                        TestCaseScriptMapping(
                            test_case_id=case.id,
                            automation_artifact_id=artifact_row.id,
                            test_case_stable_id=case_id,
                            artifact_path=generated.path,
                        )
                    )

            mapping_check = validate_test_case_mappings(
                artifacts=[(a.path, a.test_case_stable_ids) for a in output.artifacts],
                expected_case_ids=set(case_rows.keys()),
            )
            if not mapping_check.passed:
                validation_failed = True
                project_row.status = AutomationProjectStatus.failed
            elif validation_failed:
                project_row.status = AutomationProjectStatus.failed
            else:
                project_row.status = AutomationProjectStatus.pending_review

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

            if validation_failed:
                await _mark_run_failed(
                    session,
                    run,
                    "validation_failed",
                    "One or more automation artifacts failed static validation.",
                )
            else:
                run.status = WorkflowRunStatus.waiting_approval
            await session.commit()
            if validation_failed:
                raise AIProviderError(
                    "automation_validation_failed",
                    "Automation artifacts failed static validation.",
                    retryable=False,
                )

    except AIProviderError as exc:
        async with factory() as session:
            run = await session.get(WorkflowRun, uuid.UUID(workflow_run_id))
            if run and run.status != WorkflowRunStatus.failed:
                await _mark_run_failed(session, run, exc.code, exc.message)
            execution = await session.scalar(
                select(AgentExecution)
                .where(AgentExecution.workflow_run_id == run.id)
                .where(AgentExecution.agent_id == AgentId.api_automation.value)
            ) if run else None
            if execution:
                execution.status = AgentExecutionStatus.failed
                execution.error_code = exc.code
                execution.error_message = exc.message
                execution.completed_at = datetime.now(UTC)
            await session.commit()
        raise


@activity.defn
async def approve_automation_review(workflow_run_id: str) -> None:
    factory = get_session_factory()
    async with factory() as session:
        run = await session.get(WorkflowRun, uuid.UUID(workflow_run_id))
        if run is None:
            raise RuntimeError("Workflow run not found.")
        project = await session.scalar(
            select(AutomationProject).where(AutomationProject.workflow_run_id == run.id)
        )
        if project:
            project.status = AutomationProjectStatus.approved
            artifacts = (
                await session.scalars(
                    select(AutomationArtifact).where(
                        AutomationArtifact.automation_project_id == project.id
                    )
                )
            ).all()
            for artifact in artifacts:
                artifact.approval_status = AutomationApprovalStatus.approved
        run.status = WorkflowRunStatus.completed
        run.completed_at = datetime.now(UTC)
        await session.commit()


@activity.defn
async def reject_automation_review(workflow_run_id: str) -> None:
    factory = get_session_factory()
    async with factory() as session:
        run = await session.get(WorkflowRun, uuid.UUID(workflow_run_id))
        if run is None:
            raise RuntimeError("Workflow run not found.")
        project = await session.scalar(
            select(AutomationProject).where(AutomationProject.workflow_run_id == run.id)
        )
        if project:
            project.status = AutomationProjectStatus.rejected
            artifacts = (
                await session.scalars(
                    select(AutomationArtifact).where(
                        AutomationArtifact.automation_project_id == project.id
                    )
                )
            ).all()
            for artifact in artifacts:
                artifact.approval_status = AutomationApprovalStatus.rejected
        run.status = WorkflowRunStatus.cancelled
        run.completed_at = datetime.now(UTC)
        await session.commit()