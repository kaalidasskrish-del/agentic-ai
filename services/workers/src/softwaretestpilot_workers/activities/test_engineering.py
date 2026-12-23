from __future__ import annotations

import uuid
from datetime import UTC, datetime
from decimal import Decimal

from pydantic import ValidationError
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession
from temporalio import activity

from softwaretestpilot_api.domain.test_enums import (
    TestDatasetKind,
    TestDerivation,
    TestReviewStatus,
)
from softwaretestpilot_api.domain.workflow_enums import (
    AgentExecutionStatus,
    WorkflowRunStatus,
    WorkflowTaskStatus,
)
from softwaretestpilot_api.infrastructure.models.entities import Project
from softwaretestpilot_api.infrastructure.models.import_entities import ProjectVersion
from softwaretestpilot_api.infrastructure.models.requirement_entities import RequirementRecord
from softwaretestpilot_api.infrastructure.models.test_entities import (
    RequirementTestMapping,
    TestCaseRecord,
    TestDataset,
    TestScenario,
    TestSuite,
)
from softwaretestpilot_api.infrastructure.models.workflow_entities import (
    AgentExecution,
    WorkflowRun,
    WorkflowTask,
)
from softwaretestpilot_shared.agents.registry import AGENT_REGISTRY, AgentId
from softwaretestpilot_shared.agents.rule_engines import (
    build_rule_test_data,
    build_rule_test_design,
)
from softwaretestpilot_shared.agents.test_data import (
    TEST_DATA_JSON_SCHEMA_HINT,
    RequirementBriefItem,
    TestCaseContextItem,
    TestDataAgentInput,
    TestDataAgentOutput,
)
from softwaretestpilot_shared.agents.test_design import (
    TEST_DESIGN_JSON_SCHEMA_HINT,
    RequirementContextItem,
    TestDesignAgentInput,
    TestDesignAgentOutput,
)
from softwaretestpilot_shared.ai import build_ai_provider
from softwaretestpilot_shared.ai.types import (
    AIProviderError,
    ProviderNotConfiguredError,
    StructuredCompletionRequest,
)
from softwaretestpilot_workers.config import get_worker_settings
from softwaretestpilot_workers.db import get_session_factory

_DESIGN_PROMPT = """You are the SoftwareTestPilot Test Design Agent.
Generate structured test suites, scenarios, and test cases from the supplied requirements only.
Every test case must reference at least one requirement stable_id.
Use derivation "derived" when test steps follow acceptance criteria or stated requirements.
Use derivation "inferred" only for careful recommendations; do not present as confirmed behavior.
Do not invent features, APIs, or acceptance criteria unsupported by requirements.
Flag ambiguous requirements in ambiguous_requirements and ambiguous_requirement_flags;
do not guess behavior.
Stable IDs: TSU-###, TSC-###, TC-###."""

_DATA_PROMPT = """You are the SoftwareTestPilot Test Data Agent.
Generate synthetic datasets for each supplied test case.
Respect declared types and domain constraints implied by requirements.
Never include real personal data, secrets, or production credentials.
Mark every value is_synthetic=true; set is_inferred only when values are suggested not explicit.
Associate datasets with test_case_stable_id and requirement_stable_ids.
Stable IDs: TD-###. Use deterministic_seed when useful."""


async def _mark_run_failed(
    session: AsyncSession, run: WorkflowRun, code: str, message: str
) -> None:
    run.status = WorkflowRunStatus.failed
    run.failure_code = code
    run.failure_message = message
    run.completed_at = datetime.now(UTC)


async def _clear_test_artifacts(session: AsyncSession, workflow_run_id: uuid.UUID) -> None:
    await session.execute(delete(TestDataset).where(TestDataset.workflow_run_id == workflow_run_id))
    await session.execute(
        delete(RequirementTestMapping).where(
            RequirementTestMapping.test_case_id.in_(
                select(TestCaseRecord.id).where(TestCaseRecord.workflow_run_id == workflow_run_id)
            )
        )
    )
    await session.execute(
        delete(TestCaseRecord).where(TestCaseRecord.workflow_run_id == workflow_run_id)
    )
    await session.execute(
        delete(TestScenario).where(TestScenario.workflow_run_id == workflow_run_id)
    )
    await session.execute(delete(TestSuite).where(TestSuite.workflow_run_id == workflow_run_id))


def _persist_rule_result(execution: AgentExecution, output_payload: dict) -> None:
    execution.status = AgentExecutionStatus.completed
    execution.output_payload = output_payload
    execution.provider_name = "rule_based"
    execution.model_name = "deterministic-v1"
    execution.completed_at = datetime.now(UTC)


async def _persist_provider_result(
    execution: AgentExecution, result, output_payload: dict
) -> None:
    execution.status = AgentExecutionStatus.completed
    execution.output_payload = output_payload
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


@activity.defn
async def run_test_design(workflow_run_id: str) -> None:
    settings = get_worker_settings()
    factory = get_session_factory()
    agent_def = AGENT_REGISTRY[AgentId.test_design]

    async with factory() as session:
        run = await session.get(WorkflowRun, uuid.UUID(workflow_run_id))
        if run is None:
            raise RuntimeError("Workflow run not found.")
        await _clear_test_artifacts(session, run.id)
        run.status = WorkflowRunStatus.running
        run.started_at = datetime.now(UTC)
        task = WorkflowTask(
            workflow_run_id=run.id,
            task_key="test_design",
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
                .where(AgentExecution.agent_id == AgentId.test_design.value)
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

            requirements = list(
                (
                    await session.scalars(
                        select(RequirementRecord)
                        .where(RequirementRecord.project_version_id == version.id)
                        .order_by(RequirementRecord.stable_id.asc())
                    )
                ).all()
            )
            if not requirements:
                await _mark_run_failed(
                    session,
                    run,
                    "no_requirements",
                    "Generate requirements before test design.",
                )
                execution.status = AgentExecutionStatus.failed
                execution.error_code = "no_requirements"
                execution.error_message = run.failure_message
                execution.completed_at = datetime.now(UTC)
                task.status = WorkflowTaskStatus.failed
                task.completed_at = datetime.now(UTC)
                await session.commit()
                return

            agent_input = TestDesignAgentInput(
                project_name=project.name,
                project_version_label=version.label,
                requirements=[
                    RequirementContextItem(
                        stable_id=item.stable_id,
                        category=item.category,
                        description=item.description,
                        priority=item.priority,
                        source_reference=item.source_reference,
                        acceptance_criteria=list(item.acceptance_criteria or []),
                        ambiguities=list(item.ambiguities or []),
                    )
                    for item in requirements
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
                system_prompt=_DESIGN_PROMPT,
                user_prompt=agent_input.model_dump_json(indent=2),
                json_schema_hint=TEST_DESIGN_JSON_SCHEMA_HINT,
                correlation_id=correlation_id,
                timeout_seconds=settings.ai_timeout_seconds,
                max_retries=settings.ai_max_retries,
            )
            result = await provider.complete_json(request)
            try:
                output = TestDesignAgentOutput.model_validate(result.parsed_json or {})
            except ValidationError as exc:
                raise AIProviderError(
                    "agent_output_invalid",
                    f"Test Design output failed schema validation: {exc}",
                    retryable=False,
                ) from exc
        except ProviderNotConfiguredError:
            rule_based = True
            output = build_rule_test_design(agent_input)

        async with factory() as session:
            run = await session.get(WorkflowRun, uuid.UUID(workflow_run_id))
            execution = await session.scalar(
                select(AgentExecution)
                .where(AgentExecution.workflow_run_id == run.id)
                .where(AgentExecution.agent_id == AgentId.test_design.value)
            )
            task = (
                await session.get(WorkflowTask, execution.workflow_task_id)
                if execution
                else None
            )
            assert run and execution and task

            suite_map: dict[str, TestSuite] = {}
            scenario_map: dict[str, TestScenario] = {}
            for suite in output.suites:
                row = TestSuite(
                    workspace_id=run.workspace_id,
                    project_id=run.project_id,
                    project_version_id=run.project_version_id,
                    workflow_run_id=run.id,
                    agent_execution_id=execution.id,
                    stable_id=suite.stable_id,
                    name=suite.name,
                    description=suite.description,
                )
                session.add(row)
                await session.flush()
                suite_map[suite.stable_id] = row

            for scenario in output.scenarios:
                parent = suite_map.get(scenario.suite_stable_id)
                if parent is None:
                    continue
                row = TestScenario(
                    test_suite_id=parent.id,
                    workflow_run_id=run.id,
                    stable_id=scenario.stable_id,
                    title=scenario.title,
                    description=scenario.description,
                    requirement_stable_ids=scenario.requirement_stable_ids,
                )
                session.add(row)
                await session.flush()
                scenario_map[scenario.stable_id] = row

            requirements = list(
                (
                    await session.scalars(
                        select(RequirementRecord).where(
                            RequirementRecord.project_version_id == run.project_version_id
                        )
                    )
                ).all()
            )
            req_by_stable = {item.stable_id: item for item in requirements}

            for case in output.test_cases:
                scenario = scenario_map.get(case.scenario_stable_id)
                if scenario is None:
                    continue
                suite_row = await session.get(TestSuite, scenario.test_suite_id)
                if suite_row is None:
                    continue
                case_row = TestCaseRecord(
                    workspace_id=run.workspace_id,
                    project_id=run.project_id,
                    project_version_id=run.project_version_id,
                    test_suite_id=suite_row.id,
                    test_scenario_id=scenario.id,
                    workflow_run_id=run.id,
                    design_execution_id=execution.id,
                    stable_id=case.stable_id,
                    title=case.title,
                    test_type=case.test_type,
                    priority=case.priority,
                    risk_level=case.risk_level,
                    preconditions=case.preconditions,
                    steps=case.steps,
                    expected_result=case.expected_result,
                    automation_suitability=case.automation_suitability,
                    derivation=TestDerivation(case.derivation),
                    is_inferred=case.derivation == "inferred",
                    ambiguous_requirement_flags=case.ambiguous_requirement_flags,
                    review_status=TestReviewStatus.pending_review,
                )
                session.add(case_row)
                await session.flush()
                for req_stable in case.requirement_stable_ids:
                    req = req_by_stable.get(req_stable)
                    if req is None:
                        continue
                    session.add(
                        RequirementTestMapping(
                            requirement_id=req.id,
                            test_case_id=case_row.id,
                            requirement_stable_id=req_stable,
                            test_case_stable_id=case.stable_id,
                        )
                    )

            if rule_based:
                _persist_rule_result(execution, output.model_dump())
            else:
                await _persist_provider_result(execution, result, output.model_dump())
            task.status = WorkflowTaskStatus.completed
            task.completed_at = datetime.now(UTC)
            await session.commit()

    except AIProviderError as exc:
        async with factory() as session:
            run = await session.get(WorkflowRun, uuid.UUID(workflow_run_id))
            if run:
                await _mark_run_failed(session, run, exc.code, exc.message)
                execution = await session.scalar(
                    select(AgentExecution)
                    .where(AgentExecution.workflow_run_id == run.id)
                    .where(AgentExecution.agent_id == AgentId.test_design.value)
                )
                if execution:
                    execution.status = AgentExecutionStatus.failed
                    execution.error_code = exc.code
                    execution.error_message = exc.message
                    execution.completed_at = datetime.now(UTC)
                await session.commit()
        raise


@activity.defn
async def mark_test_design_pending_review(workflow_run_id: str) -> None:
    factory = get_session_factory()
    async with factory() as session:
        run = await session.get(WorkflowRun, uuid.UUID(workflow_run_id))
        if run is None:
            raise RuntimeError("Workflow run not found.")
        run.status = WorkflowRunStatus.waiting_approval
        await session.commit()


@activity.defn
async def approve_test_design_review(workflow_run_id: str) -> None:
    factory = get_session_factory()
    async with factory() as session:
        run = await session.get(WorkflowRun, uuid.UUID(workflow_run_id))
        if run is None:
            raise RuntimeError("Workflow run not found.")
        cases = (
            await session.scalars(
                select(TestCaseRecord).where(TestCaseRecord.workflow_run_id == run.id)
            )
        ).all()
        for case in cases:
            case.review_status = TestReviewStatus.approved
        run.status = WorkflowRunStatus.running
        await session.commit()


@activity.defn
async def run_test_data(workflow_run_id: str) -> None:
    settings = get_worker_settings()
    factory = get_session_factory()
    agent_def = AGENT_REGISTRY[AgentId.test_data]

    async with factory() as session:
        run = await session.get(WorkflowRun, uuid.UUID(workflow_run_id))
        if run is None:
            raise RuntimeError("Workflow run not found.")
        await session.execute(
            delete(TestDataset).where(TestDataset.workflow_run_id == run.id)
        )
        task = WorkflowTask(
            workflow_run_id=run.id,
            task_key="test_data",
            status=WorkflowTaskStatus.running,
            sequence=2,
            started_at=datetime.now(UTC),
        )
        session.add(task)
        await session.flush()
        design_execution = await session.scalar(
            select(AgentExecution)
            .where(AgentExecution.workflow_run_id == run.id)
            .where(AgentExecution.agent_id == AgentId.test_design.value)
        )
        execution = AgentExecution(
            workflow_run_id=run.id,
            workflow_task_id=task.id,
            parent_execution_id=design_execution.id if design_execution else None,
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
                .where(AgentExecution.agent_id == AgentId.test_data.value)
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
            test_cases = list(
                (
                    await session.scalars(
                        select(TestCaseRecord)
                        .where(TestCaseRecord.workflow_run_id == run.id)
                        .order_by(TestCaseRecord.stable_id.asc())
                    )
                ).all()
            )
            if not test_cases:
                await _mark_run_failed(
                    session, run, "no_test_cases", "No test cases for data generation."
                )
                execution.status = AgentExecutionStatus.failed
                execution.error_code = "no_test_cases"
                execution.error_message = run.failure_message
                execution.completed_at = datetime.now(UTC)
                task.status = WorkflowTaskStatus.failed
                task.completed_at = datetime.now(UTC)
                await session.commit()
                return

            mappings = list(
                (
                    await session.scalars(
                        select(RequirementTestMapping).where(
                            RequirementTestMapping.test_case_id.in_(
                                [item.id for item in test_cases]
                            )
                        )
                    )
                ).all()
            )
            req_ids = {mapping.requirement_id for mapping in mappings}
            requirements = list(
                (
                    await session.scalars(
                        select(RequirementRecord).where(RequirementRecord.id.in_(req_ids))
                    )
                ).all()
            )
            req_map = {item.stable_id: item for item in requirements}
            case_reqs: dict[str, list[str]] = {}
            for mapping in mappings:
                case_reqs.setdefault(mapping.test_case_stable_id, []).append(
                    mapping.requirement_stable_id
                )

            agent_input = TestDataAgentInput(
                project_name=project.name if project else "",
                project_version_label=version.label if version else "",
                test_cases=[
                    TestCaseContextItem(
                        stable_id=item.stable_id,
                        title=item.title,
                        test_type=item.test_type,
                        requirement_stable_ids=case_reqs.get(item.stable_id, []),
                        preconditions=list(item.preconditions or []),
                        steps=list(item.steps or []),
                        expected_result=item.expected_result,
                    )
                    for item in test_cases
                ],
                requirements=[
                    RequirementBriefItem(
                        stable_id=item.stable_id,
                        description=item.description,
                        source_reference=item.source_reference,
                    )
                    for item in req_map.values()
                ],
            )
            execution.input_payload = agent_input.model_dump()
            correlation_id = run.correlation_id
            case_by_stable = {item.stable_id: item for item in test_cases}
            await session.commit()

        rule_based = False
        result = None
        try:
            provider = build_ai_provider(settings.ai_provider_config())
            request = StructuredCompletionRequest(
                system_prompt=_DATA_PROMPT,
                user_prompt=agent_input.model_dump_json(indent=2),
                json_schema_hint=TEST_DATA_JSON_SCHEMA_HINT,
                correlation_id=correlation_id,
                timeout_seconds=settings.ai_timeout_seconds,
                max_retries=settings.ai_max_retries,
            )
            result = await provider.complete_json(request)
            try:
                output = TestDataAgentOutput.model_validate(result.parsed_json or {})
            except ValidationError as exc:
                raise AIProviderError(
                    "agent_output_invalid",
                    f"Test Data output failed schema validation: {exc}",
                    retryable=False,
                ) from exc
        except ProviderNotConfiguredError:
            rule_based = True
            output = build_rule_test_data(agent_input)

        async with factory() as session:
            run = await session.get(WorkflowRun, uuid.UUID(workflow_run_id))
            execution = await session.scalar(
                select(AgentExecution)
                .where(AgentExecution.workflow_run_id == run.id)
                .where(AgentExecution.agent_id == AgentId.test_data.value)
            )
            task = (
                await session.get(WorkflowTask, execution.workflow_task_id)
                if execution
                else None
            )
            assert run and execution and task

            for dataset in output.datasets:
                case = case_by_stable.get(dataset.test_case_stable_id)
                if case is None:
                    continue
                inferred = any(value.is_inferred for value in dataset.values)
                session.add(
                    TestDataset(
                        workspace_id=run.workspace_id,
                        project_id=run.project_id,
                        project_version_id=run.project_version_id,
                        test_case_id=case.id,
                        workflow_run_id=run.id,
                        data_execution_id=execution.id,
                        stable_id=dataset.stable_id,
                        test_case_stable_id=dataset.test_case_stable_id,
                        requirement_stable_ids=dataset.requirement_stable_ids,
                        dataset_kind=TestDatasetKind(dataset.dataset_kind),
                        label=dataset.label,
                        description=dataset.description,
                        payload=[value.model_dump() for value in dataset.values],
                        deterministic_seed=dataset.deterministic_seed,
                        is_synthetic=all(value.is_synthetic for value in dataset.values),
                        is_inferred=inferred,
                    )
                )

            if rule_based:
                _persist_rule_result(execution, output.model_dump())
            else:
                await _persist_provider_result(execution, result, output.model_dump())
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
                    select(AgentExecution)
                    .where(AgentExecution.workflow_run_id == run.id)
                    .where(AgentExecution.agent_id == AgentId.test_data.value)
                )
                if execution:
                    execution.status = AgentExecutionStatus.failed
                    execution.error_code = exc.code
                    execution.error_message = exc.message
                    execution.completed_at = datetime.now(UTC)
                await session.commit()
        raise