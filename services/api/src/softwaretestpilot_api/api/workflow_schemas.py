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
