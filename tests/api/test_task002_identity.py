import uuid

import pytest
from httpx import AsyncClient
from tests.conftest import unique_email

PASSWORD = "CorrectHorseBattery1!"


async def register(client: AsyncClient, email: str, display_name: str = "QA Engineer") -> dict:
    response = await client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": PASSWORD, "display_name": display_name},
    )
    assert response.status_code == 201
    return response.json()


async def login(client: AsyncClient, email: str) -> None:
    response = await client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": PASSWORD},
    )
    assert response.status_code == 200


@pytest.mark.asyncio
async def test_register_login_logout_and_me(client: AsyncClient) -> None:
    email = unique_email("auth")
    await register(client, email)

    me = await client.get("/api/v1/auth/me")
    assert me.status_code == 200
    assert me.json()["email"] == email
    assert "password" not in me.text

    logout = await client.post("/api/v1/auth/logout")
    assert logout.status_code == 204

    denied = await client.get("/api/v1/auth/me")
    assert denied.status_code == 401
    assert denied.json()["error"]["code"] == "unauthenticated"


@pytest.mark.asyncio
async def test_invalid_credentials_rejected(client: AsyncClient) -> None:
    email = unique_email("bad-login")
    await register(client, email)
    await client.post("/api/v1/auth/logout")

    response = await client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": "WrongPassword123!"},
    )
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "invalid_credentials"


@pytest.mark.asyncio
async def test_workspace_project_lifecycle_and_tenant_isolation(client: AsyncClient) -> None:
    owner_email = unique_email("owner")
    intruder_email = unique_email("intruder")

    await register(client, owner_email)
    workspace_response = await client.post(
        "/api/v1/workspaces",
        json={"name": "Acme QA", "description": "Primary workspace"},
    )
    assert workspace_response.status_code == 201
    workspace = workspace_response.json()

    project_response = await client.post(
        f"/api/v1/workspaces/{workspace['id']}/projects",
        json={
            "name": "Payments service",
            "description": "Regression suite backlog",
            "primary_language": "TypeScript",
            "technology_tags": ["react", "postgres"],
        },
    )
    assert project_response.status_code == 201
    project = project_response.json()

    await client.post("/api/v1/auth/logout")

    await register(client, intruder_email)
    other_workspace = (
        await client.post("/api/v1/workspaces", json={"name": "Intruder workspace"})
    ).json()

    cross_workspace_project = await client.get(
        f"/api/v1/workspaces/{other_workspace['id']}/projects/{project['id']}"
    )
    assert cross_workspace_project.status_code == 404

    cross_workspace_as_wrong_tenant = await client.get(
        f"/api/v1/workspaces/{workspace['id']}/projects/{project['id']}"
    )
    assert cross_workspace_as_wrong_tenant.status_code == 403

    await client.post("/api/v1/auth/logout")
    await login(client, owner_email)

    details = await client.get(f"/api/v1/workspaces/{workspace['id']}/projects/{project['id']}")
    assert details.status_code == 200
    assert details.json()["name"] == "Payments service"


@pytest.mark.asyncio
async def test_role_enforcement_for_member_management(client: AsyncClient) -> None:
    owner_email = unique_email("owner-role")
    member_email = unique_email("member-role")

    owner = await register(client, owner_email)
    workspace = (
        await client.post("/api/v1/workspaces", json={"name": "Role testing"})
    ).json()

    invitation = await client.post(
        f"/api/v1/workspaces/{workspace['id']}/invitations",
        json={"email": member_email, "role": "member"},
    )
    assert invitation.status_code == 201
    token = invitation.json()["accept_token"]
    assert token

    await client.post("/api/v1/auth/logout")
    member = await register(client, member_email)
    accepted = await client.post("/api/v1/invitations/accept", json={"token": token})
    assert accepted.status_code == 200

    forbidden_role_change = await client.patch(
        f"/api/v1/workspaces/{workspace['id']}/members/{owner['id']}",
        json={"role": "viewer"},
    )
    assert forbidden_role_change.status_code == 403

    await client.post("/api/v1/auth/logout")
    await login(client, owner_email)

    allowed_role_change = await client.patch(
        f"/api/v1/workspaces/{workspace['id']}/members/{member['id']}",
        json={"role": "viewer"},
    )
    assert allowed_role_change.status_code == 200
    assert allowed_role_change.json()["role"] == "viewer"


@pytest.mark.asyncio
async def test_unauthenticated_workspace_access_denied(client: AsyncClient) -> None:
    response = await client.get(f"/api/v1/workspaces/{uuid.uuid4()}")
    assert response.status_code == 401