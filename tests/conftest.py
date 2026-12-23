import os
import subprocess
import sys
import uuid
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from sqlalchemy import text
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

os.environ.setdefault(
    "STP_DATABASE_URL",
    "postgresql+asyncpg://softwaretestpilot:change-me@localhost:5433/softwaretestpilot",
)
os.environ.setdefault("STP_ENVIRONMENT", "test")
os.environ.setdefault("STP_EXECUTION_RUNNER_MODE", "subprocess")
os.environ.setdefault(
    "STP_SESSION_SECRET",
    "test-session-secret-with-sufficient-length-32",
)

from softwaretestpilot_api.config import get_settings  # noqa: E402
from softwaretestpilot_api.infrastructure.database import create_session_factory  # noqa: E402
from softwaretestpilot_api.main import app  # noqa: E402


@asynccontextmanager
async def _test_lifespan(_: FastAPI) -> AsyncIterator[None]:
    yield


app.router.lifespan_context = _test_lifespan  # type: ignore[attr-defined]


@pytest.fixture(scope="session", autouse=True)
def _clear_settings_cache() -> None:
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


@pytest.fixture(scope="session")
def database_url() -> str:
    return os.environ["STP_DATABASE_URL"]


@pytest.fixture
async def engine(database_url: str) -> AsyncIterator[AsyncEngine]:
    test_engine = create_async_engine(database_url, pool_pre_ping=True)
    yield test_engine
    await test_engine.dispose()


@pytest.fixture(scope="session", autouse=True)
def migrated_schema() -> None:
    root = Path(__file__).resolve().parents[1]
    subprocess.run(
        [sys.executable, "-m", "alembic", "upgrade", "head"],
        cwd=root,
        check=True,
    )


@pytest.fixture(autouse=True)
async def clean_tables(engine: AsyncEngine) -> AsyncIterator[None]:
    async with engine.begin() as connection:
        await connection.execute(
            text(
                "TRUNCATE intelligence_events, quality_recommendations, quality_metrics, "
                "quality_assessment_runs, failure_findings, failure_analysis_runs, "
                "execution_artifacts, execution_events, test_results, execution_tasks, "
                "execution_runs, test_case_script_mappings, automation_validation_results, "
                "automation_artifacts, automation_projects, test_datasets, "
                "requirement_test_mappings, test_cases, test_scenarios, "
                "test_suites, requirements, agent_executions, workflow_tasks, workflow_runs, "
                "discovery_findings, technology_inventory_items, discovery_jobs, "
                "import_artifacts, project_versions, project_imports, github_connections, "
                "audit_events, projects, workspace_invitations, workspace_members, workspaces, "
                "sessions, users RESTART IDENTITY CASCADE"
            )
        )
    yield


@pytest.fixture
async def session_factory(engine: AsyncEngine) -> async_sessionmaker[AsyncSession]:
    return create_session_factory(engine)


@pytest.fixture
async def client(
    engine: AsyncEngine,
    session_factory: async_sessionmaker[AsyncSession],
) -> AsyncIterator[AsyncClient]:
    app.state.database_engine = engine
    app.state.session_factory = session_factory

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as http_client:
        yield http_client


def unique_email(prefix: str = "user") -> str:
    return f"{prefix}-{uuid.uuid4().hex[:10]}@example.com"
