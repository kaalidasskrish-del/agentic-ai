from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class ExecutionManifestTask(BaseModel):
    task_id: str
    kind: Literal["api_pytest", "playwright"]
    artifact_path: str
    artifact_version: int
    automation_artifact_id: str
    test_case_stable_id: str | None = None


class ExecutionManifest(BaseModel):
    execution_run_id: str
    correlation_id: str
    target_base_url: str
    network_allowlist: list[str] = Field(default_factory=list)
    timeout_seconds: int = 600
    tasks: list[ExecutionManifestTask]


class RunnerTestResultItem(BaseModel):
    test_name: str
    nodeid: str
    status: Literal["passed", "failed", "skipped", "error"]
    duration_ms: int | None = None
    failure_message: str | None = None
    test_case_stable_id: str | None = None


class RunnerEvidenceItem(BaseModel):
    relative_path: str
    evidence_type: str
    content_type: str
    metadata: dict = Field(default_factory=dict)


class RunnerTaskResultItem(BaseModel):
    task_id: str
    status: Literal["completed", "failed", "cancelled", "skipped"]
    duration_ms: int | None = None
    tests: list[RunnerTestResultItem] = Field(default_factory=list)
    stdout: str = ""
    stderr: str = ""
    failure_message: str | None = None
    evidence: list[RunnerEvidenceItem] = Field(default_factory=list)


class RunnerResultBundle(BaseModel):
    status: Literal["completed", "failed", "cancelled"]
    failure_message: str | None = None
    environment: dict = Field(default_factory=dict)
    tasks: list[RunnerTaskResultItem] = Field(default_factory=list)