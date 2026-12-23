import uuid
from datetime import datetime

from pydantic import BaseModel, Field

from softwaretestpilot_api.domain.import_enums import ImportSourceType, ImportStatus


class ProjectImportResponse(BaseModel):
    id: uuid.UUID
    workspace_id: uuid.UUID
    project_id: uuid.UUID
    source_type: ImportSourceType
    source_reference: str
    branch: str | None
    commit_sha: str | None
    status: ImportStatus
    progress_step: str | None
    progress_message: str | None
    failure_code: str | None
    failure_message: str | None
    retry_count: int
    retried_from_import_id: uuid.UUID | None
    started_at: datetime | None
    completed_at: datetime | None
    created_at: datetime

    model_config = {"from_attributes": True}


class GitHubImportRequest(BaseModel):
    repository: str = Field(min_length=3, max_length=512)
    branch: str | None = Field(default=None, max_length=255)


class GitHubConnectRequest(BaseModel):
    access_token: str = Field(min_length=10, max_length=512)


class GitHubConnectionResponse(BaseModel):
    github_login: str
    connected: bool = True


class GitHubRepositoryResponse(BaseModel):
    full_name: str
    default_branch: str
    private: str


class DiscoveryFindingResponse(BaseModel):
    id: uuid.UUID
    category: str
    finding_key: str
    title: str
    value: str | None
    source_file: str | None
    evidence: str | None
    confidence: str
    detection_method: str

    model_config = {"from_attributes": True}


class ProjectVersionResponse(BaseModel):
    id: uuid.UUID
    version_number: int
    label: str
    import_id: uuid.UUID
    created_at: datetime

    model_config = {"from_attributes": True}


class ProjectVersionDetailResponse(ProjectVersionResponse):
    findings: list[DiscoveryFindingResponse] = Field(default_factory=list)
