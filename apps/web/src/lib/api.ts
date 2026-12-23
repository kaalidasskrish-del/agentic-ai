export class ApiError extends Error {
  constructor(
    readonly code: string,
    message: string,
    readonly status: number,
  ) {
    super(message);
    this.name = "ApiError";
  }
}

type ErrorEnvelope = {
  error?: { code?: string; message?: string };
};

async function parseResponse<T>(response: Response): Promise<T> {
  if (response.status === 204 || response.status === 205) {
    return undefined as T;
  }
  const text = await response.text();
  const payload = text
    ? (JSON.parse(text) as T & ErrorEnvelope)
    : ({} as T & ErrorEnvelope);
  if (!response.ok) {
    const code =
      typeof payload.error?.code === "string"
        ? payload.error.code
        : "request_failed";
    const message =
      typeof payload.error?.message === "string"
        ? payload.error.message
        : "Request failed.";
    throw new ApiError(code, message, response.status);
  }
  return payload;
}

export async function apiRequest<T>(
  path: string,
  init?: RequestInit,
): Promise<T> {
  const response = await fetch(path, {
    ...init,
    credentials: "include",
    headers: {
      "Content-Type": "application/json",
      ...(init?.headers ?? {}),
    },
  });
  return parseResponse<T>(response);
}

export type User = {
  id: string;
  email: string;
  display_name: string;
  created_at: string;
};

export type Workspace = {
  id: string;
  name: string;
  slug: string;
  description: string | null;
  created_at: string;
  updated_at: string;
};

export type WorkspaceRole = "owner" | "admin" | "member" | "viewer";

export type WorkspaceMember = {
  id: string;
  user: User;
  role: WorkspaceRole;
  created_at: string;
};

export type Project = {
  id: string;
  workspace_id: string;
  name: string;
  slug: string;
  description: string | null;
  status: "active" | "archived";
  primary_language: string | null;
  technology_tags: string[];
  created_at: string;
  updated_at: string;
  archived_at: string | null;
};

export const authApi = {
  me: () => apiRequest<User>("/api/v1/auth/me"),
  register: (body: { email: string; password: string; display_name: string }) =>
    apiRequest<User>("/api/v1/auth/register", {
      method: "POST",
      body: JSON.stringify(body),
    }),
  login: (body: { email: string; password: string }) =>
    apiRequest<User>("/api/v1/auth/login", {
      method: "POST",
      body: JSON.stringify(body),
    }),
  logout: () => apiRequest<void>("/api/v1/auth/logout", { method: "POST" }),
};

export const workspaceApi = {
  list: () => apiRequest<Workspace[]>("/api/v1/workspaces"),
  create: (body: { name: string; description?: string }) =>
    apiRequest<Workspace>("/api/v1/workspaces", {
      method: "POST",
      body: JSON.stringify(body),
    }),
  get: (id: string) => apiRequest<Workspace>(`/api/v1/workspaces/${id}`),
  update: (id: string, body: { name?: string; description?: string }) =>
    apiRequest<Workspace>(`/api/v1/workspaces/${id}`, {
      method: "PATCH",
      body: JSON.stringify(body),
    }),
  delete: (id: string) =>
    apiRequest<void>(`/api/v1/workspaces/${id}`, { method: "DELETE" }),
  members: (id: string) =>
    apiRequest<WorkspaceMember[]>(`/api/v1/workspaces/${id}/members`),
  invite: (id: string, body: { email: string; role: WorkspaceRole }) =>
    apiRequest<{
      id: string;
      email: string;
      role: WorkspaceRole;
      accept_token?: string;
    }>(`/api/v1/workspaces/${id}/invitations`, {
      method: "POST",
      body: JSON.stringify(body),
    }),
  updateMemberRole: (
    workspaceId: string,
    userId: string,
    role: WorkspaceRole,
  ) =>
    apiRequest<WorkspaceMember>(
      `/api/v1/workspaces/${workspaceId}/members/${userId}`,
      { method: "PATCH", body: JSON.stringify({ role }) },
    ),
  removeMember: (workspaceId: string, userId: string) =>
    apiRequest<void>(`/api/v1/workspaces/${workspaceId}/members/${userId}`, {
      method: "DELETE",
    }),
};

export type ProjectImport = {
  id: string;
  workspace_id: string;
  project_id: string;
  source_type: "zip" | "github";
  source_reference: string;
  branch: string | null;
  commit_sha: string | null;
  status: string;
  progress_step: string | null;
  progress_message: string | null;
  failure_code: string | null;
  failure_message: string | null;
  retry_count: number;
  retried_from_import_id: string | null;
  started_at: string | null;
  completed_at: string | null;
  created_at: string;
};

export type DiscoveryFinding = {
  id: string;
  category: string;
  finding_key: string;
  title: string;
  value: string | null;
  source_file: string | null;
  evidence: string | null;
  confidence: string;
  detection_method: string;
};

export type ProjectVersionDetail = {
  id: string;
  version_number: number;
  label: string;
  import_id: string;
  created_at: string;
  findings: DiscoveryFinding[];
};

export const importApi = {
  uploadZip: async (workspaceId: string, projectId: string, file: File) => {
    const form = new FormData();
    form.append("file", file);
    const response = await fetch(
      `/api/v1/workspaces/${workspaceId}/projects/${projectId}/imports/zip`,
      { method: "POST", credentials: "include", body: form },
    );
    return parseResponse<ProjectImport>(response);
  },
  startGithubImport: (
    workspaceId: string,
    projectId: string,
    body: { repository: string; branch?: string },
  ) =>
    apiRequest<ProjectImport>(
      `/api/v1/workspaces/${workspaceId}/projects/${projectId}/imports/github`,
      { method: "POST", body: JSON.stringify(body) },
    ),
  connectGitHub: (access_token: string) =>
    apiRequest<{ github_login: string }>("/api/v1/github/connection", {
      method: "POST",
      body: JSON.stringify({ access_token }),
    }),
  list: (workspaceId: string, projectId: string) =>
    apiRequest<ProjectImport[]>(
      `/api/v1/workspaces/${workspaceId}/projects/${projectId}/imports`,
    ),
  get: (workspaceId: string, projectId: string, importId: string) =>
    apiRequest<ProjectImport>(
      `/api/v1/workspaces/${workspaceId}/projects/${projectId}/imports/${importId}`,
    ),
  retry: (workspaceId: string, projectId: string, importId: string) =>
    apiRequest<ProjectImport>(
      `/api/v1/workspaces/${workspaceId}/projects/${projectId}/imports/${importId}/retry`,
      { method: "POST" },
    ),
  cancel: (workspaceId: string, projectId: string, importId: string) =>
    apiRequest<ProjectImport>(
      `/api/v1/workspaces/${workspaceId}/projects/${projectId}/imports/${importId}/cancel`,
      { method: "POST" },
    ),
  listVersions: (workspaceId: string, projectId: string) =>
    apiRequest<ProjectVersionDetail[]>(
      `/api/v1/workspaces/${workspaceId}/projects/${projectId}/imports/versions`,
    ),
  getVersion: (workspaceId: string, projectId: string, versionId: string) =>
    apiRequest<ProjectVersionDetail>(
      `/api/v1/workspaces/${workspaceId}/projects/${projectId}/imports/versions/${versionId}`,
    ),
};

export const projectApi = {
  list: (workspaceId: string) =>
    apiRequest<{ items: Project[]; total: number }>(
      `/api/v1/workspaces/${workspaceId}/projects`,
    ),
  create: (
    workspaceId: string,
    body: {
      name: string;
      description?: string;
      primary_language?: string;
      technology_tags?: string[];
    },
  ) =>
    apiRequest<Project>(`/api/v1/workspaces/${workspaceId}/projects`, {
      method: "POST",
      body: JSON.stringify(body),
    }),
  get: (workspaceId: string, projectId: string) =>
    apiRequest<Project>(
      `/api/v1/workspaces/${workspaceId}/projects/${projectId}`,
    ),
  update: (
    workspaceId: string,
    projectId: string,
    body: Partial<{
      name: string;
      description: string;
      primary_language: string;
      technology_tags: string[];
    }>,
  ) =>
    apiRequest<Project>(
      `/api/v1/workspaces/${workspaceId}/projects/${projectId}`,
      { method: "PATCH", body: JSON.stringify(body) },
    ),
  archive: (workspaceId: string, projectId: string) =>
    apiRequest<Project>(
      `/api/v1/workspaces/${workspaceId}/projects/${projectId}/archive`,
      { method: "POST" },
    ),
};

export type AIProviderStatus = {
  provider: string;
  configured: boolean;
  model: string;
};

export type AgentExecution = {
  id: string;
  workflow_run_id: string;
  agent_id: string;
  agent_version: string;
  status: string;
  provider_name: string | null;
  model_name: string | null;
  prompt_tokens: number | null;
  completion_tokens: number | null;
  estimated_cost_usd: string | null;
  correlation_id: string;
  retry_count: number;
  error_code: string | null;
  error_message: string | null;
  started_at: string | null;
  completed_at: string | null;
  created_at: string;
};

export type WorkflowRun = {
  id: string;
  workspace_id: string;
  project_id: string;
  project_version_id: string;
  workflow_type: string;
  status: string;
  correlation_id: string;
  temporal_workflow_id: string | null;
  failure_code: string | null;
  failure_message: string | null;
  started_at: string | null;
  completed_at: string | null;
  created_at: string;
  agent_executions: AgentExecution[];
};

export type RequirementRecord = {
  id: string;
  stable_id: string;
  category: string;
  description: string;
  priority: string;
  source_reference: string;
  confidence: string;
  is_inferred: boolean;
  acceptance_criteria: string[];
  dependencies: string[];
  ambiguities: string[];
  validation_status: string;
  workflow_run_id: string;
  agent_execution_id: string;
  created_at: string;
};

export const workflowApi = {
  aiStatus: () => apiRequest<AIProviderStatus>("/api/v1/ai/status"),
  listWorkflows: (workspaceId: string, projectId: string) =>
    apiRequest<WorkflowRun[]>(
      `/api/v1/workspaces/${workspaceId}/projects/${projectId}/workflows`,
    ),
  analyzeRequirements: (
    workspaceId: string,
    projectId: string,
    versionId: string,
  ) =>
    apiRequest<WorkflowRun>(
      `/api/v1/workspaces/${workspaceId}/projects/${projectId}/versions/${versionId}/requirements/analyze`,
      { method: "POST" },
    ),
  listRequirements: (
    workspaceId: string,
    projectId: string,
    versionId: string,
  ) =>
    apiRequest<RequirementRecord[]>(
      `/api/v1/workspaces/${workspaceId}/projects/${projectId}/versions/${versionId}/requirements`,
    ),
};
