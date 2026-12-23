import uuid
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from softwaretestpilot_api.application.audit import record_audit
from softwaretestpilot_api.application.errors import ApplicationError
from softwaretestpilot_api.application.security import slugify
from softwaretestpilot_api.application.workspace_service import require_membership
from softwaretestpilot_api.domain.enums import ProjectStatus
from softwaretestpilot_api.domain.permissions import (
    PROJECT_ARCHIVE,
    PROJECT_CREATE,
    PROJECT_READ,
    PROJECT_UPDATE,
    has_role,
)
from softwaretestpilot_api.infrastructure.models.entities import Project, User


async def unique_project_slug(db: AsyncSession, *, workspace_id: uuid.UUID, name: str) -> str:
    base = slugify(name)
    candidate = base
    suffix = 1
    while await db.scalar(
        select(Project.id)
        .where(Project.workspace_id == workspace_id)
        .where(Project.slug == candidate)
    ):
        candidate = f"{base}-{suffix}"
        suffix += 1
    return candidate


async def list_projects(
    db: AsyncSession,
    *,
    workspace_id: uuid.UUID,
    user_id: uuid.UUID,
    include_archived: bool = False,
) -> list[Project]:
    membership = await require_membership(db, workspace_id=workspace_id, user_id=user_id)
    if not has_role(membership.role, PROJECT_READ):
        raise ApplicationError("forbidden", "You are not allowed to view projects.", 403)
    stmt = select(Project).where(Project.workspace_id == workspace_id).order_by(Project.name.asc())
    if not include_archived:
        stmt = stmt.where(Project.status == ProjectStatus.active)
    return list((await db.scalars(stmt)).all())


async def get_project(
    db: AsyncSession,
    *,
    workspace_id: uuid.UUID,
    project_id: uuid.UUID,
    user_id: uuid.UUID,
) -> Project:
    membership = await require_membership(db, workspace_id=workspace_id, user_id=user_id)
    if not has_role(membership.role, PROJECT_READ):
        raise ApplicationError("forbidden", "You are not allowed to view this project.", 403)
    project = await db.scalar(
        select(Project).where(Project.workspace_id == workspace_id).where(Project.id == project_id)
    )
    if project is None:
        raise ApplicationError("project_not_found", "Project not found.", 404)
    return project


async def create_project(
    db: AsyncSession,
    *,
    workspace_id: uuid.UUID,
    actor: User,
    name: str,
    description: str | None,
    primary_language: str | None,
    technology_tags: list[str],
) -> Project:
    membership = await require_membership(db, workspace_id=workspace_id, user_id=actor.id)
    if not has_role(membership.role, PROJECT_CREATE):
        raise ApplicationError("forbidden", "You are not allowed to create projects.", 403)
    project = Project(
        workspace_id=workspace_id,
        name=name.strip(),
        slug=await unique_project_slug(db, workspace_id=workspace_id, name=name),
        description=description.strip() if description else None,
        primary_language=primary_language.strip() if primary_language else None,
        technology_tags=technology_tags,
        status=ProjectStatus.active,
    )
    db.add(project)
    await db.flush()
    await record_audit(
        db,
        event_type="project.created",
        resource_type="project",
        actor_user_id=actor.id,
        workspace_id=workspace_id,
        resource_id=str(project.id),
        metadata={"slug": project.slug},
    )
    return project


async def update_project(
    db: AsyncSession,
    *,
    workspace_id: uuid.UUID,
    project_id: uuid.UUID,
    actor: User,
    name: str | None,
    description: str | None,
    primary_language: str | None,
    technology_tags: list[str] | None,
) -> Project:
    membership = await require_membership(db, workspace_id=workspace_id, user_id=actor.id)
    if not has_role(membership.role, PROJECT_UPDATE):
        raise ApplicationError("forbidden", "You are not allowed to update this project.", 403)
    project = await get_project(
        db, workspace_id=workspace_id, project_id=project_id, user_id=actor.id
    )
    _ = membership
    if name is not None:
        project.name = name.strip()
    if description is not None:
        project.description = description.strip() or None
    if primary_language is not None:
        project.primary_language = primary_language.strip() or None
    if technology_tags is not None:
        project.technology_tags = technology_tags
    await record_audit(
        db,
        event_type="project.updated",
        resource_type="project",
        actor_user_id=actor.id,
        workspace_id=workspace_id,
        resource_id=str(project.id),
    )
    return project


async def archive_project(
    db: AsyncSession,
    *,
    workspace_id: uuid.UUID,
    project_id: uuid.UUID,
    actor: User,
) -> Project:
    membership = await require_membership(db, workspace_id=workspace_id, user_id=actor.id)
    if not has_role(membership.role, PROJECT_ARCHIVE):
        raise ApplicationError("forbidden", "You are not allowed to archive this project.", 403)
    project = await get_project(
        db, workspace_id=workspace_id, project_id=project_id, user_id=actor.id
    )
    _ = membership
    project.status = ProjectStatus.archived
    project.archived_at = datetime.now(UTC)
    await record_audit(
        db,
        event_type="project.archived",
        resource_type="project",
        actor_user_id=actor.id,
        workspace_id=workspace_id,
        resource_id=str(project.id),
    )
    return project
