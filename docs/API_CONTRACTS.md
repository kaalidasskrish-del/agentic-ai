# API Contracts

Base path: `/api/v1`  
Errors use `{ "error": { "code", "message", "details?" } }`.

## Authentication (`/auth`)

Cookie-based sessions (`stp_session`, HttpOnly, SameSite=Lax). CORS allows credentials from configured origins. Vite dev proxies `/api` to the API process.

| Method | Path | Auth | Description |
| --- | --- | --- | --- |
| POST | `/auth/register` | No | Create user; sets session cookie |
| POST | `/auth/login` | No | Validate credentials; sets session cookie |
| POST | `/auth/logout` | Optional | Revoke session; clears cookie |
| GET | `/auth/me` | Yes | Current user profile (no secrets) |

Register/login body: `email`, `password` (min 12), `display_name` (register only).

## Workspaces (`/workspaces`)

| Method | Path | Role | Description |
| --- | --- | --- | --- |
| GET | `/workspaces` | Member | List caller workspaces |
| POST | `/workspaces` | User | Create workspace; caller becomes owner |
| GET | `/workspaces/{id}` | Member | Workspace details |
| PATCH | `/workspaces/{id}` | Owner/Admin | Update name/description |
| DELETE | `/workspaces/{id}` | Owner | Delete workspace |
| GET | `/workspaces/{id}/members` | Member | List members |
| POST | `/workspaces/{id}/invitations` | Owner/Admin | Invite by email |
| PATCH | `/workspaces/{id}/members/{user_id}` | Owner | Change member role |
| DELETE | `/workspaces/{id}/members/{user_id}` | Owner/Admin | Remove member |

## Invitations (`/invitations`)

| Method | Path | Auth | Description |
| --- | --- | --- | --- |
| POST | `/invitations/accept` | Yes | Accept invitation token |

Non-production API responses may include `accept_token` on invitation create when email delivery is not configured.

## Projects (`/workspaces/{workspace_id}/projects`)

| Method | Path | Role | Description |
| --- | --- | --- | --- |
| GET | `/workspaces/{id}/projects` | Member+ | List projects (`include_archived`) |
| POST | `/workspaces/{id}/projects` | Owner/Admin/Member | Create project |
| GET | `/workspaces/{id}/projects/{project_id}` | Member+ | Project details |
| PATCH | `/workspaces/{id}/projects/{project_id}` | Owner/Admin/Member | Update metadata |
| POST | `/workspaces/{id}/projects/{project_id}/archive` | Owner/Admin/Member | Archive project |

Project fields: `name`, `slug`, `description`, `status`, `primary_language`, `technology_tags[]`.

## Authorization model

Roles per workspace: `owner`, `admin`, `member`, `viewer`. All workspace-scoped queries filter by membership and workspace ID. Cross-workspace IDs return `403` or `404` as appropriate.

## Project imports (`/workspaces/{workspace_id}/projects/{project_id}/imports`)

| Method | Path | Role | Description |
| --- | --- | --- | --- |
| GET | `/imports` | Import | List imports |
| POST | `/imports/zip` | Import | Multipart ZIP upload; starts Temporal workflow |
| POST | `/imports/github` | Import | GitHub repo import (`repository`, `branch`) |
| GET | `/imports/{import_id}` | Member+ | Import status/progress |
| POST | `/imports/{import_id}/cancel` | Import | Cancel in-flight import |
| POST | `/imports/{import_id}/retry` | Import | Retry failed/cancelled import (new row + workflow) |
| GET | `/imports/versions` | Member+ | List project versions |
| GET | `/imports/versions/{version_id}` | Member+ | Version detail + discovery findings |

## GitHub (`/github`)

| Method | Path | Auth | Description |
| --- | --- | --- | --- |
| POST | `/github/connection` | Yes | Connect PAT (`access_token`); never returns token |
| GET | `/github/repositories` | Yes | List repos for connected user |