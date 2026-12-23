from functools import lru_cache

from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from softwaretestpilot_workers.config import get_worker_settings


@lru_cache
def get_engine() -> AsyncEngine:
    settings = get_worker_settings()
    return create_async_engine(settings.database_url, pool_pre_ping=True)


def get_session_factory() -> async_sessionmaker[AsyncSession]:
    return async_sessionmaker(get_engine(), expire_on_commit=False, autoflush=False)
