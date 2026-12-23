import uuid
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from softwaretestpilot_api.application.audit import record_audit
from softwaretestpilot_api.application.errors import ApplicationError
from softwaretestpilot_api.application.security import (
    generate_session_token,
    hash_password,
    hash_session_token,
    session_expires_at,
    verify_password,
)
from softwaretestpilot_api.config import ApiSettings
from softwaretestpilot_api.infrastructure.models.entities import Session, User


async def register_user(
    db: AsyncSession,
    *,
    email: str,
    password: str,
    display_name: str,
) -> User:
    existing = await db.scalar(select(User).where(User.email == email.lower()))
    if existing is not None:
        raise ApplicationError("email_taken", "An account with this email already exists.", 409)

    user = User(
        email=email.lower(),
        password_hash=hash_password(password),
        display_name=display_name.strip(),
    )
    db.add(user)
    await db.flush()
    await record_audit(
        db,
        event_type="user.registered",
        resource_type="user",
        actor_user_id=user.id,
        resource_id=str(user.id),
    )
    return user


async def authenticate_user(db: AsyncSession, *, email: str, password: str) -> User:
    user = await db.scalar(select(User).where(User.email == email.lower()))
    if user is None or not verify_password(password, user.password_hash):
        raise ApplicationError("invalid_credentials", "Email or password is incorrect.", 401)
    return user


async def create_session(
    db: AsyncSession,
    settings: ApiSettings,
    *,
    user_id: uuid.UUID,
) -> tuple[str, Session]:
    raw_token = generate_session_token()
    secret = settings.session_secret.get_secret_value()
    session_row = Session(
        user_id=user_id,
        token_hash=hash_session_token(raw_token, secret),
        expires_at=session_expires_at(settings.session_ttl_hours),
    )
    db.add(session_row)
    await db.flush()
    await record_audit(
        db,
        event_type="session.created",
        resource_type="session",
        actor_user_id=user_id,
        resource_id=str(session_row.id),
    )
    return raw_token, session_row


async def resolve_session_user(
    db: AsyncSession,
    settings: ApiSettings,
    *,
    raw_token: str | None,
) -> User | None:
    if not raw_token:
        return None
    token_hash = hash_session_token(raw_token, settings.session_secret.get_secret_value())
    now = datetime.now(UTC)
    row = await db.scalar(
        select(Session)
        .where(Session.token_hash == token_hash)
        .where(Session.revoked_at.is_(None))
        .where(Session.expires_at > now)
    )
    if row is None:
        return None
    return await db.get(User, row.user_id)


async def revoke_session(
    db: AsyncSession,
    settings: ApiSettings,
    *,
    raw_token: str | None,
    actor_user_id: uuid.UUID | None,
) -> None:
    if not raw_token:
        return
    token_hash = hash_session_token(raw_token, settings.session_secret.get_secret_value())
    row = await db.scalar(select(Session).where(Session.token_hash == token_hash))
    if row is None or row.revoked_at is not None:
        return
    row.revoked_at = datetime.now(UTC)
    await record_audit(
        db,
        event_type="session.revoked",
        resource_type="session",
        actor_user_id=actor_user_id or row.user_id,
        resource_id=str(row.id),
    )
