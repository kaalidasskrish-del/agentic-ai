import uuid
from datetime import datetime

from pydantic import BaseModel, Field


class StartExecutionRequest(BaseModel):
    automation_project_id: uuid.UUID
    target_base_url: str = Field(min_length=1, max_length=2048)
    environment_name: str = Field(default="default", max_length=64)
    idempotency_key: str | None = Field(default=None, max_length=128)


class ExecutionRunResponse(BaseModel):
    id: uuid.UUID
    workflow_run_id: uuid.UUID
    automation_project_id: uuid.UUID
    project_version_id: uuid.UUID
    parent_execution_run_id: uuid.UUID | None
    correlation_id: str
    target_base_url: str
    environment_name: str
    status: str
    error_class: str | None
    failure_message: str | None
    started_at: datetime | None
    completed_at: datetime | None
    duration_ms: int | None
    runner_mode: str
    created_at: datetime


class ExecutionTaskResponse(BaseModel):
    id: uuid.UUID
    task_kind: str
    sequence: int
    artifact_path: str
    artifact_version: int
    automation_artifact_id: uuid.UUID
    status: str
    duration_ms: int | None
    failure_message: str | None


class TestResultResponse(BaseModel):
    id: uuid.UUID
    execution_task_id: uuid.UUID
    test_case_stable_id: str | None
    test_name: str
    status: str
    duration_ms: int | None
    failure_message: str | None
    output_excerpt: str | None


class ExecutionEventResponse(BaseModel):
    id: uuid.UUID
    event_type: str
    message: str
    payload: dict
    created_at: datetime


class ExecutionArtifactResponse(BaseModel):
    id: uuid.UUID
    evidence_type: str
    silo_key: str
    content_type: str
    byte_size: int | None
    download_url: str | None = None
    test_result_id: uuid.UUID | None


class ExecutionDetailResponse(BaseModel):
    run: ExecutionRunResponse
    tasks: list[ExecutionTaskResponse]
    results: list[TestResultResponse]
    events: list[ExecutionEventResponse]
    artifacts: list[ExecutionArtifactResponse]