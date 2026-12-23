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

export type TestScenarioRecord = {
  id: string;
  stable_id: string;
  title: string;
  description: string | null;
  requirement_stable_ids: string[];
  test_suite_id: string;
};

export type TestSuiteRecord = {
  id: string;
  stable_id: string;
  name: string;
  description: string | null;
  workflow_run_id: string;
  scenarios: TestScenarioRecord[];
};

export type TestCaseRecord = {
  id: string;
  stable_id: string;
  title: string;
  test_type: string;
  priority: string;
  risk_level: string;
  preconditions: string[];
  steps: string[];
  expected_result: string;
  automation_suitability: string;
  derivation: string;
  is_inferred: boolean;
  ambiguous_requirement_flags: string[];
  review_status: string;
  requirement_stable_ids: string[];
  test_scenario_id: string;
  workflow_run_id: string;
};

export type TestDatasetRecord = {
  id: string;
  stable_id: string;
  test_case_stable_id: string;
  requirement_stable_ids: string[];
  dataset_kind: string;
  label: string;
  description: string | null;
  payload: Record<string, unknown>[];
  deterministic_seed: string | null;
  is_synthetic: boolean;
  is_inferred: boolean;
  test_case_id: string;
};

export type AutomationProject = {
  id: string;
  workflow_run_id: string;
  strategy_summary: string | null;
  target_frameworks: string[];
  uncertainties: string[];
  status: string;
  created_at: string;
};

export type AutomationValidation = {
  id: string;
  passed: boolean;
  errors: Record<string, unknown>[];
  warnings: Record<string, unknown>[];
  created_at: string;
};

export type AutomationArtifact = {
  id: string;
  path: string;
  artifact_type: string;
  language: string;
  content: string;
  version: number;
  approval_status: string;
  depends_on_paths: string[];
  notes: string | null;
  test_case_stable_ids: string[];
  validations: AutomationValidation[];
  created_at: string;
};

export type ExecutionRunRecord = {
  id: string;
  workflow_run_id: string;
  automation_project_id: string;
  project_version_id: string;
  parent_execution_run_id: string | null;
  correlation_id: string;
  target_base_url: string;
  environment_name: string;
  status: string;
  error_class: string | null;
  failure_message: string | null;
  started_at: string | null;
  completed_at: string | null;
  duration_ms: number | null;
  runner_mode: string;
  created_at: string;
};

export type ExecutionDetail = {
  run: ExecutionRunRecord;
  tasks: Array<{
    id: string;
    task_kind: string;
    sequence: number;
    artifact_path: string;
    artifact_version: number;
    automation_artifact_id: string;
    status: string;
    duration_ms: number | null;
    failure_message: string | null;
  }>;
  results: Array<{
    id: string;
    execution_task_id: string;
    test_case_stable_id: string | null;
    test_name: string;
    status: string;
    duration_ms: number | null;
    failure_message: string | null;
    output_excerpt: string | null;
  }>;
  events: Array<{
    id: string;
    event_type: string;
    message: string;
    payload: Record<string, unknown>;
    created_at: string;
  }>;
  artifacts: Array<{
    id: string;
    evidence_type: string;
    silo_key: string;
    content_type: string;
    byte_size: number | null;
    download_url: string | null;
    test_result_id: string | null;
  }>;
};

export type FailureFindingRecord = {
  id: string;
  finding_stable_id: string;
  failure_analysis_run_id: string;
  execution_run_id: string;
  test_case_stable_id: string | null;
  test_name: string;
  failure_category: string;
  severity: string;
  root_cause_hypothesis: string;
  confidence_score: number;
  explanation: string;
  recommended_action: string;
  analysis_status: string;
  review_status: string;
  evidence_refs: string[];
  is_confirmed_defect: boolean;
  created_at: string;
};

export type FailureAnalysisDetail = {
  run: {
    id: string;
    execution_run_id: string;
    status: string;
    correlation_id: string;
    created_at: string;
  };
  findings: FailureFindingRecord[];
};

export type QualityAssessmentDetail = {
  run: {
    id: string;
    status: string;
    overall_score: number | null;
    narrative_summary: string | null;
    reporting_period_start: string | null;
    reporting_period_end: string | null;
    created_at: string;
  };
  metrics: Array<{
    id: string;
    metric_key: string;
    definition: string;
    calculation_method: string;
    reporting_period: string;
    value_numeric: number | null;
    value_text: string | null;
    completeness: number;
    metric_kind: string;
    explanation: string;
  }>;
  recommendations: Array<{
    id: string;
    priority: string;
    text: string;
    evidence_refs: string[];
    is_ai_generated: boolean;
  }>;
};

export const intelligenceApi = {
  listFailureAnalyses: (workspaceId: string, projectId: string) =>
    apiRequest<
      Array<{
        id: string;
        execution_run_id: string;
        status: string;
        created_at: string;
      }>
    >(
      `/api/v1/workspaces/${workspaceId}/projects/${projectId}/failure-analyses`,
    ),
  getFailureAnalysis: (
    workspaceId: string,
    projectId: string,
    failureAnalysisRunId: string,
  ) =>
    apiRequest<FailureAnalysisDetail>(
      `/api/v1/workspaces/${workspaceId}/projects/${projectId}/failure-analyses/${failureAnalysisRunId}`,
    ),
  updateFindingReview: (
    workspaceId: string,
    projectId: string,
    findingId: string,
    review_status: string,
  ) =>
    apiRequest<FailureFindingRecord>(
      `/api/v1/workspaces/${workspaceId}/projects/${projectId}/failure-findings/${findingId}`,
      { method: "PATCH", body: JSON.stringify({ review_status }) },
    ),
  listQualityAssessments: (workspaceId: string, projectId: string) =>
    apiRequest<
      Array<{
        id: string;
        status: string;
        overall_score: number | null;
        created_at: string;
      }>
    >(
      `/api/v1/workspaces/${workspaceId}/projects/${projectId}/quality-assessments`,
    ),
  getQualityAssessment: (
    workspaceId: string,
    projectId: string,
    qualityAssessmentRunId: string,
  ) =>
    apiRequest<QualityAssessmentDetail>(
      `/api/v1/workspaces/${workspaceId}/projects/${projectId}/quality-assessments/${qualityAssessmentRunId}`,
    ),
  startAnalysis: (
    workspaceId: string,
    projectId: string,
    execution_run_id: string,
  ) =>
    apiRequest<FailureAnalysisDetail>(
      `/api/v1/workspaces/${workspaceId}/projects/${projectId}/intelligence/analyze`,
      { method: "POST", body: JSON.stringify({ execution_run_id }) },
    ),
};

export const executionApi = {
  list: (workspaceId: string, projectId: string) =>
    apiRequest<ExecutionRunRecord[]>(
      `/api/v1/workspaces/${workspaceId}/projects/${projectId}/executions`,
    ),
  start: (
    workspaceId: string,
    projectId: string,
    body: {
      automation_project_id: string;
      target_base_url: string;
      environment_name?: string;
    },
  ) =>
    apiRequest<ExecutionDetail>(
      `/api/v1/workspaces/${workspaceId}/projects/${projectId}/executions`,
      { method: "POST", body: JSON.stringify(body) },
    ),
  get: (workspaceId: string, projectId: string, executionRunId: string) =>
    apiRequest<ExecutionDetail>(
      `/api/v1/workspaces/${workspaceId}/projects/${projectId}/executions/${executionRunId}`,
    ),
  cancel: (workspaceId: string, projectId: string, executionRunId: string) =>
    apiRequest<ExecutionRunRecord>(
      `/api/v1/workspaces/${workspaceId}/projects/${projectId}/executions/${executionRunId}/cancel`,
      { method: "POST" },
    ),
  rerun: (workspaceId: string, projectId: string, executionRunId: string) =>
    apiRequest<ExecutionDetail>(
      `/api/v1/workspaces/${workspaceId}/projects/${projectId}/executions/${executionRunId}/rerun`,
      { method: "POST" },
    ),
};

export const automationApi = {
  generate: (workspaceId: string, projectId: string, versionId: string) =>
    apiRequest<WorkflowRun>(
      `/api/v1/workspaces/${workspaceId}/projects/${projectId}/versions/${versionId}/automation/generate`,
      { method: "POST" },
    ),
  approve: (workspaceId: string, projectId: string, workflowRunId: string) =>
    apiRequest<WorkflowRun>(
      `/api/v1/workspaces/${workspaceId}/projects/${projectId}/workflows/${workflowRunId}/approve-automation`,
      { method: "POST" },
    ),
  reject: (workspaceId: string, projectId: string, workflowRunId: string) =>
    apiRequest<WorkflowRun>(
      `/api/v1/workspaces/${workspaceId}/projects/${projectId}/workflows/${workflowRunId}/reject-automation`,
      { method: "POST" },
    ),
  listProjects: (workspaceId: string, projectId: string, versionId: string) =>
    apiRequest<AutomationProject[]>(
      `/api/v1/workspaces/${workspaceId}/projects/${projectId}/versions/${versionId}/automation/projects`,
    ),
  listArtifacts: (workspaceId: string, projectId: string, versionId: string) =>
    apiRequest<AutomationArtifact[]>(
      `/api/v1/workspaces/${workspaceId}/projects/${projectId}/versions/${versionId}/automation/artifacts`,
    ),
};

export const testEngineeringApi = {
  generate: (
    workspaceId: string,
    projectId: string,
    versionId: string,
    body: { human_review_required?: boolean },
  ) =>
    apiRequest<WorkflowRun>(
      `/api/v1/workspaces/${workspaceId}/projects/${projectId}/versions/${versionId}/tests/generate`,
      { method: "POST", body: JSON.stringify(body) },
    ),
  approveTestDesign: (
    workspaceId: string,
    projectId: string,
    workflowRunId: string,
  ) =>
    apiRequest<WorkflowRun>(
      `/api/v1/workspaces/${workspaceId}/projects/${projectId}/workflows/${workflowRunId}/approve-test-design`,
      { method: "POST" },
    ),
  listSuites: (workspaceId: string, projectId: string, versionId: string) =>
    apiRequest<TestSuiteRecord[]>(
      `/api/v1/workspaces/${workspaceId}/projects/${projectId}/versions/${versionId}/tests/suites`,
    ),
  listCases: (workspaceId: string, projectId: string, versionId: string) =>
    apiRequest<TestCaseRecord[]>(
      `/api/v1/workspaces/${workspaceId}/projects/${projectId}/versions/${versionId}/tests/cases`,
    ),
  listDatasets: (workspaceId: string, projectId: string, versionId: string) =>
    apiRequest<TestDatasetRecord[]>(
      `/api/v1/workspaces/${workspaceId}/projects/${projectId}/versions/${versionId}/tests/datasets`,
    ),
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
