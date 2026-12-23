from softwaretestpilot_api.domain.enums import WorkspaceRole

WORKSPACE_READ = frozenset(WorkspaceRole)
WORKSPACE_UPDATE = frozenset({WorkspaceRole.owner, WorkspaceRole.admin})
WORKSPACE_DELETE = frozenset({WorkspaceRole.owner})

MEMBER_LIST = frozenset(WorkspaceRole)
MEMBER_INVITE = frozenset({WorkspaceRole.owner, WorkspaceRole.admin})
MEMBER_REMOVE = frozenset({WorkspaceRole.owner, WorkspaceRole.admin})
MEMBER_ROLE_CHANGE = frozenset({WorkspaceRole.owner})

PROJECT_CREATE = frozenset({WorkspaceRole.owner, WorkspaceRole.admin, WorkspaceRole.member})
PROJECT_READ = frozenset(WorkspaceRole)
PROJECT_UPDATE = frozenset({WorkspaceRole.owner, WorkspaceRole.admin, WorkspaceRole.member})
PROJECT_ARCHIVE = frozenset({WorkspaceRole.owner, WorkspaceRole.admin, WorkspaceRole.member})
PROJECT_IMPORT = frozenset({WorkspaceRole.owner, WorkspaceRole.admin, WorkspaceRole.member})


def has_role(role: WorkspaceRole, allowed: frozenset[WorkspaceRole]) -> bool:
    return role in allowed
