from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, Field


class AutomationProjectResponse(BaseModel):
    id: uuid.UUID
    workflow_run_id: uuid.UUID
    strategy_summary: str | None
    target_frameworks: list[str]
    uncertainties: list[str]
    status: str
    created_at: datetime


class AutomationValidationResponse(BaseModel):
    id: uuid.UUID
    passed: bool
    errors: list[dict]
    warnings: list[dict]
    created_at: datetime


class AutomationArtifactResponse(BaseModel):
    id: uuid.UUID
    path: str
    artifact_type: str
    language: str
    content: str
    version: int
    approval_status: str
    depends_on_paths: list[str]
    notes: str | None
    test_case_stable_ids: list[str] = Field(default_factory=list)
    validations: list[AutomationValidationResponse] = Field(default_factory=list)
    created_at: datetime