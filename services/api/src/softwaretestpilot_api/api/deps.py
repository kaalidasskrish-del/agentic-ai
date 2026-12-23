import uuid
from collections.abc import AsyncIterator

from fastapi import Cookie, Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from softwaretestpilot_api.application.auth_service import resolve_session_user
from softwaretestpilot_api.application.errors import ApplicationError
from softwaretestpilot_api.application.workspace_service import get_membership, require_membership
from softwaretestpilot_api.config import ApiSettings, get_settings
from softwaretestpilot_api.infrastructure.models.entities import User, WorkspaceMember


def get_session_factory(request: Request) -> async_sessionmaker[AsyncSession]:
    factory: async_sessionmaker[AsyncSession] | None = getattr(
        request.app.state, "session_factory", None
    )
    if factory is None:
        raise RuntimeError("Database session factory is not initialized.")
    return factory


async def get_db_session(
    factory: async_sessionmaker[AsyncSession] = Depends(get_session_factory),
) -> AsyncIterator[AsyncSession]:
    async with factory() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise


async def get_optional_user(
    db: AsyncSession = Depends(get_db_session),
    settings: ApiSettings = Depends(get_settings),
    session_token: str | None = Cookie(default=None, alias="stp_session"),
) -> User | None:
    return await resolve_session_user(db, settings, raw_token=session_token)


async def get_current_user(user: User | None = Depends(get_optional_user)) -> User:
    if user is None:
        raise ApplicationError("unauthenticated", "Authentication is required.", 401)
    return user


async def get_workspace_membership(
    workspace_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
) -> WorkspaceMember:
    return await require_membership(db, workspace_id=workspace_id, user_id=user.id)


async def get_workspace_membership_optional(
    workspace_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
) -> WorkspaceMember | None:
    return await get_membership(db, workspace_id=workspace_id, user_id=user.id)
