import uuid
from datetime import datetime

from pydantic import BaseModel, EmailStr, Field

from softwaretestpilot_api.domain.enums import ProjectStatus, WorkspaceRole


class UserPublic(BaseModel):
    id: uuid.UUID
    email: EmailStr
    display_name: str
    created_at: datetime

    model_config = {"from_attributes": True}


class RegisterRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=12, max_length=128)
    display_name: str = Field(min_length=1, max_length=120)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class WorkspaceCreateRequest(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    description: str | None = Field(default=None, max_length=2000)


class WorkspaceUpdateRequest(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    description: str | None = Field(default=None, max_length=2000)


class WorkspaceResponse(BaseModel):
    id: uuid.UUID
    name: str
    slug: str
    description: str | None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class WorkspaceMemberResponse(BaseModel):
    id: uuid.UUID
    user: UserPublic
    role: WorkspaceRole
    created_at: datetime

    model_config = {"from_attributes": True}


class InviteMemberRequest(BaseModel):
    email: EmailStr
    role: WorkspaceRole = WorkspaceRole.member


class InvitationCreatedResponse(BaseModel):
    id: uuid.UUID
    email: EmailStr
    role: WorkspaceRole
    expires_at: datetime
    accept_token: str | None = None

    model_config = {"from_attributes": True}


class AcceptInvitationRequest(BaseModel):
    token: str = Field(min_length=1)


class UpdateMemberRoleRequest(BaseModel):
    role: WorkspaceRole


class ProjectCreateRequest(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    description: str | None = Field(default=None, max_length=4000)
    primary_language: str | None = Field(default=None, max_length=64)
    technology_tags: list[str] = Field(default_factory=list, max_length=20)


class ProjectUpdateRequest(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    description: str | None = Field(default=None, max_length=4000)
    primary_language: str | None = Field(default=None, max_length=64)
    technology_tags: list[str] | None = Field(default=None, max_length=20)


class ProjectResponse(BaseModel):
    id: uuid.UUID
    workspace_id: uuid.UUID
    name: str
    slug: str
    description: str | None
    status: ProjectStatus
    primary_language: str | None
    technology_tags: list[str]
    created_at: datetime
    updated_at: datetime
    archived_at: datetime | None

    model_config = {"from_attributes": True}


class PaginatedProjectsResponse(BaseModel):
    items: list[ProjectResponse]
    total: int
