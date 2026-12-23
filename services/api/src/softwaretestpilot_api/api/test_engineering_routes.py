import uuid

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from temporalio.client import Client

from softwaretestpilot_api.api.deps import get_current_user, get_db_session
from softwaretestpilot_api.api.workflow_schemas import (
    StartTestEngineeringRequest,
    TestCaseResponse,
    TestDatasetResponse,
    TestScenarioResponse,
    TestSuiteResponse,
    WorkflowRunResponse,
)
from softwaretestpilot_api.api.workflows_routes import (
    _workflow_run_response,
    assert_can_read_project,
    get_temporal_client,
)
from softwaretestpilot_api.application.test_engineering_service import (
    approve_test_design_for_run,
    create_test_engineering_run,
)
from softwaretestpilot_api.config import ApiSettings, get_settings
from softwaretestpilot_api.infrastructure.models.entities import User
from softwaretestpilot_api.infrastructure.models.test_entities import (
    RequirementTestMapping,
    TestCaseRecord,
    TestDataset,
    TestScenario,
    TestSuite,
)
from softwaretestpilot_api.infrastructure.models.workflow_entities import AgentExecution

router = APIRouter(
    prefix="/workspaces/{workspace_id}/projects/{project_id}",
    tags=["test-engineering"],
)


@router.post(
    "/versions/{project_version_id}/tests/generate",
    response_model=WorkflowRunResponse,
)
async def start_test_engineering(
    workspace_id: uuid.UUID,
    project_id: uuid.UUID,
    project_version_id: uuid.UUID,
    body: StartTestEngineeringRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
    settings: ApiSettings = Depends(get_settings),
    temporal: Client = Depends(get_temporal_client),
) -> WorkflowRunResponse:
    run = await create_test_engineering_run(
        db,
        settings,
        temporal,
        workspace_id=workspace_id,
        project_id=project_id,
        project_version_id=project_version_id,
        actor=user,
        human_review_required=body.human_review_required,
    )
    await db.refresh(run)
    return _workflow_run_response(run, [])


@router.post(
    "/workflows/{workflow_run_id}/approve-test-design",
    response_model=WorkflowRunResponse,
)
async def approve_test_design(
    workspace_id: uuid.UUID,
    project_id: uuid.UUID,
    workflow_run_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
    temporal: Client = Depends(get_temporal_client),
) -> WorkflowRunResponse:
    run = await approve_test_design_for_run(
        db,
        temporal,
        workspace_id=workspace_id,
        project_id=project_id,
        workflow_run_id=workflow_run_id,
        actor=user,
    )
    executions = list(
        (
            await db.scalars(
                select(AgentExecution)
                .where(AgentExecution.workflow_run_id == run.id)
                .order_by(AgentExecution.created_at.asc())
            )
        ).all()
    )
    return _workflow_run_response(run, executions)


@router.get(
    "/versions/{project_version_id}/tests/suites",
    response_model=list[TestSuiteResponse],
)
async def list_test_suites(
    workspace_id: uuid.UUID,
    project_id: uuid.UUID,
    project_version_id: uuid.UUID,
    workflow_run_id: uuid.UUID | None = None,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
) -> list[TestSuiteResponse]:
    await assert_can_read_project(
        db, workspace_id=workspace_id, project_id=project_id, user_id=user.id
    )
    query = (
        select(TestSuite)
        .where(TestSuite.workspace_id == workspace_id)
        .where(TestSuite.project_id == project_id)
        .where(TestSuite.project_version_id == project_version_id)
        .order_by(TestSuite.created_at.desc())
    )
    if workflow_run_id is not None:
        query = query.where(TestSuite.workflow_run_id == workflow_run_id)
    suites = list((await db.scalars(query)).all())
    responses: list[TestSuiteResponse] = []
    for suite in suites:
        scenarios = list(
            (
                await db.scalars(
                    select(TestScenario)
                    .where(TestScenario.test_suite_id == suite.id)
                    .order_by(TestScenario.stable_id.asc())
                )
            ).all()
        )
        responses.append(
            TestSuiteResponse(
                id=suite.id,
                stable_id=suite.stable_id,
                name=suite.name,
                description=suite.description,
                workflow_run_id=suite.workflow_run_id,
                scenarios=[
                    TestScenarioResponse(
                        id=scenario.id,
                        stable_id=scenario.stable_id,
                        title=scenario.title,
                        description=scenario.description,
                        requirement_stable_ids=list(scenario.requirement_stable_ids or []),
                        test_suite_id=scenario.test_suite_id,
                    )
                    for scenario in scenarios
                ],
            )
        )
    return responses


@router.get(
    "/versions/{project_version_id}/tests/cases",
    response_model=list[TestCaseResponse],
)
async def list_test_cases(
    workspace_id: uuid.UUID,
    project_id: uuid.UUID,
    project_version_id: uuid.UUID,
    workflow_run_id: uuid.UUID | None = None,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
) -> list[TestCaseResponse]:
    await assert_can_read_project(
        db, workspace_id=workspace_id, project_id=project_id, user_id=user.id
    )
    query = (
        select(TestCaseRecord)
        .where(TestCaseRecord.workspace_id == workspace_id)
        .where(TestCaseRecord.project_id == project_id)
        .where(TestCaseRecord.project_version_id == project_version_id)
        .order_by(TestCaseRecord.stable_id.asc())
    )
    if workflow_run_id is not None:
        query = query.where(TestCaseRecord.workflow_run_id == workflow_run_id)
    cases = list((await db.scalars(query)).all())
    responses: list[TestCaseResponse] = []
    for case in cases:
        mappings = list(
            (
                await db.scalars(
                    select(RequirementTestMapping).where(
                        RequirementTestMapping.test_case_id == case.id
                    )
                )
            ).all()
        )
        responses.append(
            TestCaseResponse(
                id=case.id,
                stable_id=case.stable_id,
                title=case.title,
                test_type=case.test_type,
                priority=case.priority,
                risk_level=case.risk_level,
                preconditions=list(case.preconditions or []),
                steps=list(case.steps or []),
                expected_result=case.expected_result,
                automation_suitability=case.automation_suitability,
                derivation=case.derivation.value
                if hasattr(case.derivation, "value")
                else str(case.derivation),
                is_inferred=case.is_inferred,
                ambiguous_requirement_flags=list(case.ambiguous_requirement_flags or []),
                review_status=case.review_status.value
                if hasattr(case.review_status, "value")
                else str(case.review_status),
                requirement_stable_ids=[item.requirement_stable_id for item in mappings],
                test_scenario_id=case.test_scenario_id,
                workflow_run_id=case.workflow_run_id,
            )
        )
    return responses


@router.get(
    "/versions/{project_version_id}/tests/datasets",
    response_model=list[TestDatasetResponse],
)
async def list_test_datasets(
    workspace_id: uuid.UUID,
    project_id: uuid.UUID,
    project_version_id: uuid.UUID,
    workflow_run_id: uuid.UUID | None = None,
    test_case_id: uuid.UUID | None = None,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
) -> list[TestDatasetResponse]:
    await assert_can_read_project(
        db, workspace_id=workspace_id, project_id=project_id, user_id=user.id
    )
    query = (
        select(TestDataset)
        .where(TestDataset.workspace_id == workspace_id)
        .where(TestDataset.project_id == project_id)
        .where(TestDataset.project_version_id == project_version_id)
        .order_by(TestDataset.stable_id.asc())
    )
    if workflow_run_id is not None:
        query = query.where(TestDataset.workflow_run_id == workflow_run_id)
    if test_case_id is not None:
        query = query.where(TestDataset.test_case_id == test_case_id)
    rows = list((await db.scalars(query)).all())
    return [
        TestDatasetResponse(
            id=row.id,
            stable_id=row.stable_id,
            test_case_stable_id=row.test_case_stable_id,
            requirement_stable_ids=list(row.requirement_stable_ids or []),
            dataset_kind=row.dataset_kind.value
            if hasattr(row.dataset_kind, "value")
            else str(row.dataset_kind),
            label=row.label,
            description=row.description,
            payload=list(row.payload or []),
            deterministic_seed=row.deterministic_seed,
            is_synthetic=row.is_synthetic,
            is_inferred=row.is_inferred,
            test_case_id=row.test_case_id,
        )
        for row in rows
    ]