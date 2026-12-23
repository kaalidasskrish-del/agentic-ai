import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload

from softwaretestpilot_api.application.audit import record_audit
from softwaretestpilot_api.application.errors import ApplicationError
from softwaretestpilot_api.application.security import (
    generate_invitation_token,
    hash_session_token,
    slugify,
)
from softwaretestpilot_api.config import ApiSettings
from softwaretestpilot_api.domain.enums import WorkspaceRole
from softwaretestpilot_api.domain.permissions import (
    MEMBER_INVITE,
    MEMBER_REMOVE,
    MEMBER_ROLE_CHANGE,
    WORKSPACE_DELETE,
    WORKSPACE_UPDATE,
    has_role,
)
from softwaretestpilot_api.infrastructure.models.entities import (
    User,
    Workspace,
    WorkspaceInvitation,
    WorkspaceMember,
)


async def unique_workspace_slug(db: AsyncSession, name: str) -> str:
    base = slugify(name)
    candidate = base
    suffix = 1
    while await db.scalar(select(Workspace.id).where(Workspace.slug == candidate)):
        candidate = f"{base}-{suffix}"
        suffix += 1
    return candidate


async def get_membership(
    db: AsyncSession, *, workspace_id: uuid.UUID, user_id: uuid.UUID
) -> WorkspaceMember | None:
    return await db.scalar(
        select(WorkspaceMember)
        .where(WorkspaceMember.workspace_id == workspace_id)
        .where(WorkspaceMember.user_id == user_id)
    )


async def require_membership(
    db: AsyncSession, *, workspace_id: uuid.UUID, user_id: uuid.UUID
) -> WorkspaceMember:
    membership = await get_membership(db, workspace_id=workspace_id, user_id=user_id)
    if membership is None:
        raise ApplicationError(
            "workspace_forbidden",
            "You do not have access to this workspace.",
            403,
        )
    return membership


def require_permission(membership: WorkspaceMember, allowed: frozenset[WorkspaceRole]) -> None:
    if not has_role(membership.role, allowed):
        raise ApplicationError("forbidden", "You are not allowed to perform this action.", 403)


async def create_workspace(
    db: AsyncSession,
    *,
    owner: User,
    name: str,
    description: str | None,
) -> Workspace:
    workspace = Workspace(
        name=name.strip(),
        slug=await unique_workspace_slug(db, name),
        description=description.strip() if description else None,
    )
    db.add(workspace)
    await db.flush()
    db.add(WorkspaceMember(workspace_id=workspace.id, user_id=owner.id, role=WorkspaceRole.owner))
    await record_audit(
        db,
        event_type="workspace.created",
        resource_type="workspace",
        actor_user_id=owner.id,
        workspace_id=workspace.id,
        resource_id=str(workspace.id),
        metadata={"slug": workspace.slug},
    )
    return workspace


async def list_workspaces_for_user(db: AsyncSession, *, user_id: uuid.UUID) -> list[Workspace]:
    stmt = (
        select(Workspace)
        .join(WorkspaceMember, WorkspaceMember.workspace_id == Workspace.id)
        .where(WorkspaceMember.user_id == user_id)
        .order_by(Workspace.name.asc())
    )
    return list((await db.scalars(stmt)).all())


async def get_workspace_for_user(
    db: AsyncSession, *, workspace_id: uuid.UUID, user_id: uuid.UUID
) -> Workspace:
    membership = await require_membership(db, workspace_id=workspace_id, user_id=user_id)
    workspace = await db.get(Workspace, workspace_id)
    if workspace is None:
        raise ApplicationError("workspace_not_found", "Workspace not found.", 404)
    _ = membership
    return workspace


async def update_workspace(
    db: AsyncSession,
    *,
    workspace_id: uuid.UUID,
    actor: User,
    name: str | None,
    description: str | None,
) -> Workspace:
    membership = await require_membership(db, workspace_id=workspace_id, user_id=actor.id)
    require_permission(membership, WORKSPACE_UPDATE)
    workspace = await db.get(Workspace, workspace_id)
    if workspace is None:
        raise ApplicationError("workspace_not_found", "Workspace not found.", 404)
    if name is not None:
        workspace.name = name.strip()
    if description is not None:
        workspace.description = description.strip() or None
    await record_audit(
        db,
        event_type="workspace.updated",
        resource_type="workspace",
        actor_user_id=actor.id,
        workspace_id=workspace.id,
        resource_id=str(workspace.id),
    )
    return workspace


async def delete_workspace(db: AsyncSession, *, workspace_id: uuid.UUID, actor: User) -> None:
    membership = await require_membership(db, workspace_id=workspace_id, user_id=actor.id)
    require_permission(membership, WORKSPACE_DELETE)
    workspace = await db.get(Workspace, workspace_id)
    if workspace is None:
        raise ApplicationError("workspace_not_found", "Workspace not found.", 404)
    await record_audit(
        db,
        event_type="workspace.deleted",
        resource_type="workspace",
        actor_user_id=actor.id,
        workspace_id=workspace.id,
        resource_id=str(workspace.id),
    )
    await db.delete(workspace)


async def list_members(
    db: AsyncSession, *, workspace_id: uuid.UUID, actor_id: uuid.UUID
) -> list[WorkspaceMember]:
    await require_membership(db, workspace_id=workspace_id, user_id=actor_id)
    stmt = (
        select(WorkspaceMember)
        .where(WorkspaceMember.workspace_id == workspace_id)
        .options(joinedload(WorkspaceMember.user))
        .order_by(WorkspaceMember.created_at.asc())
    )
    return list((await db.scalars(stmt)).unique().all())


async def invite_member(
    db: AsyncSession,
    settings: ApiSettings,
    *,
    workspace_id: uuid.UUID,
    actor: User,
    email: str,
    role: WorkspaceRole,
) -> tuple[WorkspaceInvitation, str]:
    if role == WorkspaceRole.owner:
        raise ApplicationError("invalid_role", "Invitations cannot grant the owner role.", 422)
    membership = await require_membership(db, workspace_id=workspace_id, user_id=actor.id)
    require_permission(membership, MEMBER_INVITE)

    existing_member = await db.scalar(
        select(WorkspaceMember)
        .join(User, User.id == WorkspaceMember.user_id)
        .where(WorkspaceMember.workspace_id == workspace_id)
        .where(User.email == email.lower())
    )
    if existing_member is not None:
        raise ApplicationError("already_member", "This user is already a workspace member.", 409)

    raw_token = generate_invitation_token()
    invitation = WorkspaceInvitation(
        workspace_id=workspace_id,
        email=email.lower(),
        role=role,
        token_hash=hash_session_token(raw_token, settings.session_secret.get_secret_value()),
        invited_by_user_id=actor.id,
        expires_at=datetime.now(UTC) + timedelta(days=7),
    )
    db.add(invitation)
    await record_audit(
        db,
        event_type="workspace.invitation_created",
        resource_type="workspace_invitation",
        actor_user_id=actor.id,
        workspace_id=workspace_id,
        resource_id=str(invitation.id),
        metadata={"email": invitation.email, "role": role.value},
    )
    await db.flush()
    return invitation, raw_token


async def accept_invitation(
    db: AsyncSession,
    settings: ApiSettings,
    *,
    raw_token: str,
    user: User,
) -> WorkspaceMember:
    token_hash = hash_session_token(raw_token, settings.session_secret.get_secret_value())
    now = datetime.now(UTC)
    invitation = await db.scalar(
        select(WorkspaceInvitation)
        .where(WorkspaceInvitation.token_hash == token_hash)
        .where(WorkspaceInvitation.accepted_at.is_(None))
        .where(WorkspaceInvitation.expires_at > now)
    )
    if invitation is None:
        raise ApplicationError("invitation_invalid", "Invitation is invalid or expired.", 400)
    if user.email != invitation.email:
        raise ApplicationError(
            "invitation_email_mismatch",
            "Sign in with the email address that received the invitation.",
            403,
        )
    existing = await get_membership(db, workspace_id=invitation.workspace_id, user_id=user.id)
    if existing is not None:
        invitation.accepted_at = now
        await db.refresh(existing, attribute_names=["user"])
        return existing

    member = WorkspaceMember(
        workspace_id=invitation.workspace_id,
        user_id=user.id,
        role=invitation.role,
    )
    db.add(member)
    invitation.accepted_at = now
    await db.flush()
    await db.refresh(member, attribute_names=["user"])
    await record_audit(
        db,
        event_type="workspace.invitation_accepted",
        resource_type="workspace_invitation",
        actor_user_id=user.id,
        workspace_id=invitation.workspace_id,
        resource_id=str(invitation.id),
    )
    return member


async def update_member_role(
    db: AsyncSession,
    *,
    workspace_id: uuid.UUID,
    actor: User,
    target_user_id: uuid.UUID,
    role: WorkspaceRole,
) -> WorkspaceMember:
    actor_membership = await require_membership(db, workspace_id=workspace_id, user_id=actor.id)
    require_permission(actor_membership, MEMBER_ROLE_CHANGE)
    if role == WorkspaceRole.owner:
        raise ApplicationError(
            "invalid_role", "Transfer ownership is not supported in this task.", 422
        )

    target = await get_membership(db, workspace_id=workspace_id, user_id=target_user_id)
    if target is None:
        raise ApplicationError("member_not_found", "Member not found.", 404)
    if target.role == WorkspaceRole.owner:
        raise ApplicationError("forbidden", "The workspace owner role cannot be changed here.", 403)

    target.role = role
    await record_audit(
        db,
        event_type="workspace.member_role_changed",
        resource_type="workspace_member",
        actor_user_id=actor.id,
        workspace_id=workspace_id,
        resource_id=str(target.id),
        metadata={"role": role.value, "user_id": str(target_user_id)},
    )
    return target


async def remove_member(
    db: AsyncSession,
    *,
    workspace_id: uuid.UUID,
    actor: User,
    target_user_id: uuid.UUID,
) -> None:
    actor_membership = await require_membership(db, workspace_id=workspace_id, user_id=actor.id)
    require_permission(actor_membership, MEMBER_REMOVE)
    target = await get_membership(db, workspace_id=workspace_id, user_id=target_user_id)
    if target is None:
        raise ApplicationError("member_not_found", "Member not found.", 404)
    if target.role == WorkspaceRole.owner:
        raise ApplicationError("forbidden", "The workspace owner cannot be removed.", 403)
    if target.user_id == actor.id and actor_membership.role != WorkspaceRole.owner:
        raise ApplicationError(
            "forbidden", "You cannot remove yourself with your current role.", 403
        )

    await record_audit(
        db,
        event_type="workspace.member_removed",
        resource_type="workspace_member",
        actor_user_id=actor.id,
        workspace_id=workspace_id,
        resource_id=str(target.id),
        metadata={"user_id": str(target_user_id)},
    )
    await db.delete(target)
