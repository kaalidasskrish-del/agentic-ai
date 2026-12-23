from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, Field


class AIProviderStatusResponse(BaseModel):
    provider: str
    configured: bool
    model: str


class AgentExecutionResponse(BaseModel):
    id: uuid.UUID
    workflow_run_id: uuid.UUID
    agent_id: str
    agent_version: str
    status: str
    provider_name: str | None
    model_name: str | None
    prompt_tokens: int | None
    completion_tokens: int | None
    estimated_cost_usd: Decimal | None
    correlation_id: str
    retry_count: int
    error_code: str | None
    error_message: str | None
    started_at: datetime | None
    completed_at: datetime | None
    created_at: datetime


class WorkflowRunResponse(BaseModel):
    id: uuid.UUID
    workspace_id: uuid.UUID
    project_id: uuid.UUID
    project_version_id: uuid.UUID
    workflow_type: str
    status: str
    correlation_id: str
    temporal_workflow_id: str | None
    failure_code: str | None
    failure_message: str | None
    started_at: datetime | None
    completed_at: datetime | None
    created_at: datetime
    agent_executions: list[AgentExecutionResponse] = Field(default_factory=list)


class StartTestEngineeringRequest(BaseModel):
    human_review_required: bool = True


class TestScenarioResponse(BaseModel):
    id: uuid.UUID
    stable_id: str
    title: str
    description: str | None
    requirement_stable_ids: list[str]
    test_suite_id: uuid.UUID


class TestSuiteResponse(BaseModel):
    id: uuid.UUID
    stable_id: str
    name: str
    description: str | None
    workflow_run_id: uuid.UUID
    scenarios: list[TestScenarioResponse] = Field(default_factory=list)


class TestCaseResponse(BaseModel):
    id: uuid.UUID
    stable_id: str
    title: str
    test_type: str
    priority: str
    risk_level: str
    preconditions: list[str]
    steps: list[str]
    expected_result: str
    automation_suitability: str
    derivation: str
    is_inferred: bool
    ambiguous_requirement_flags: list[str]
    review_status: str
    requirement_stable_ids: list[str]
    test_scenario_id: uuid.UUID
    workflow_run_id: uuid.UUID


class TestDatasetResponse(BaseModel):
    id: uuid.UUID
    stable_id: str
    test_case_stable_id: str
    requirement_stable_ids: list[str]
    dataset_kind: str
    label: str
    description: str | None
    payload: list[dict]
    deterministic_seed: str | None
    is_synthetic: bool
    is_inferred: bool
    test_case_id: uuid.UUID


class RequirementRecordResponse(BaseModel):
    id: uuid.UUID
    stable_id: str
    category: str
    description: str
    priority: str
    source_reference: str
    confidence: str
    is_inferred: bool
    acceptance_criteria: list[str]
    dependencies: list[str]
    ambiguities: list[str]
    validation_status: str
    workflow_run_id: uuid.UUID
    agent_execution_id: uuid.UUID
    created_at: datetime
