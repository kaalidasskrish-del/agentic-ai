import { useCallback, useEffect, useState } from "react";
import { Link, useParams, useSearchParams } from "react-router-dom";

import { LoadingState } from "@/components/feedback-states";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import {
  ApiError,
  automationApi,
  importApi,
  workflowApi,
  type AutomationArtifact,
  type AutomationProject,
  type ProjectVersionDetail,
  type WorkflowRun,
} from "@/lib/api";

export function ProjectAutomationPage() {
  const { workspaceId = "", projectId = "" } = useParams();
  const [searchParams, setSearchParams] = useSearchParams();
  const [versions, setVersions] = useState<ProjectVersionDetail[]>([]);
  const [projects, setProjects] = useState<AutomationProject[]>([]);
  const [artifacts, setArtifacts] = useState<AutomationArtifact[]>([]);
  const [workflows, setWorkflows] = useState<WorkflowRun[]>([]);
  const [selectedArtifactId, setSelectedArtifactId] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [generating, setGenerating] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const selectedVersionId =
    searchParams.get("version") ?? versions[0]?.id ?? "";

  const pendingRun = workflows.find(
    (run) =>
      run.project_version_id === selectedVersionId &&
      run.workflow_type === "automation_generation" &&
      run.status === "waiting_approval",
  );

  const reload = useCallback(async () => {
    const versionList = await importApi.listVersions(workspaceId, projectId);
    setVersions(versionList);
    const versionId =
      searchParams.get("version") && versionList.some((v) => v.id === searchParams.get("version"))
        ? (searchParams.get("version") as string)
        : versionList[0]?.id ?? "";
    if (!versionId) {
      setProjects([]);
      setArtifacts([]);
      setWorkflows([]);
      return;
    }
    const [projectList, artifactList, runList] = await Promise.all([
      automationApi.listProjects(workspaceId, projectId, versionId),
      automationApi.listArtifacts(workspaceId, projectId, versionId),
      workflowApi.listWorkflows(workspaceId, projectId),
    ]);
    setProjects(projectList);
    setArtifacts(artifactList);
    setWorkflows(runList.filter((run) => run.workflow_type === "automation_generation"));
  }, [workspaceId, projectId, searchParams]);

  useEffect(() => {
    void reload()
      .catch((err: unknown) => {
        setError(err instanceof ApiError ? err.message : "Unable to load automation.");
      })
      .finally(() => setLoading(false));
  }, [reload]);

  async function generate() {
    if (!selectedVersionId) return;
    setGenerating(true);
    setError(null);
    try {
      await automationApi.generate(workspaceId, projectId, selectedVersionId);
      await reload();
    } catch (err: unknown) {
      setError(err instanceof ApiError ? err.message : "Generation failed.");
    } finally {
      setGenerating(false);
    }
  }

  async function approve(approve: boolean) {
    if (!pendingRun) return;
    try {
      if (approve) {
        await automationApi.approve(workspaceId, projectId, pendingRun.id);
      } else {
        await automationApi.reject(workspaceId, projectId, pendingRun.id);
      }
      await reload();
    } catch (err: unknown) {
      setError(err instanceof ApiError ? err.message : "Review action failed.");
    }
  }

  const selectedArtifact = artifacts.find((item) => item.id === selectedArtifactId) ?? artifacts[0];

  if (loading) {
    return <LoadingState title="Loading automation" />;
  }

  return (
    <div className="mx-auto max-w-6xl space-y-6">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h1 className="text-2xl font-semibold">Automation</h1>
          <p className="text-sm text-muted-foreground">
            Generated Playwright and API scripts with static validation.
          </p>
        </div>
        <div className="flex gap-2">
          <Button variant="outline" asChild>
            <Link to={`/w/${workspaceId}/projects/${projectId}/tests`}>Tests</Link>
          </Button>
          <Button disabled={!selectedVersionId || generating} onClick={() => void generate()}>
            {generating ? "Generating…" : "Generate automation"}
          </Button>
          {pendingRun ? (
            <>
              <Button variant="outline" onClick={() => void approve(true)}>
                Approve
              </Button>
              <Button variant="outline" onClick={() => void approve(false)}>
                Reject
              </Button>
            </>
          ) : null}
        </div>
      </div>

      {error ? (
        <p className="text-sm text-destructive" role="alert">
          {error}
        </p>
      ) : null}

      <Card>
        <CardHeader>
          <CardTitle className="text-base">Version</CardTitle>
        </CardHeader>
        <CardContent className="flex flex-wrap gap-2">
          {versions.map((version) => (
            <Button
              key={version.id}
              size="sm"
              variant={version.id === selectedVersionId ? "default" : "outline"}
              onClick={() => setSearchParams({ version: version.id })}
            >
              {version.label}
            </Button>
          ))}
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle className="text-base">Automation projects</CardTitle>
        </CardHeader>
        <CardContent className="space-y-2 text-sm">
          {projects.length === 0 ? (
            <p className="text-muted-foreground">No automation projects yet.</p>
          ) : (
            projects.map((project) => (
              <div key={project.id} className="rounded-md border p-3">
                <p className="font-medium">{project.status}</p>
                <p>{project.strategy_summary}</p>
                <p className="text-muted-foreground">
                  Frameworks: {project.target_frameworks.join(", ")}
                </p>
              </div>
            ))
          )}
        </CardContent>
      </Card>

      <div className="grid gap-4 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle className="text-base">Artifacts ({artifacts.length})</CardTitle>
          </CardHeader>
          <CardContent className="space-y-2">
            {artifacts.map((artifact) => (
              <button
                key={artifact.id}
                type="button"
                className={`w-full rounded-md border p-2 text-left text-sm ${
                  selectedArtifact?.id === artifact.id ? "border-primary" : ""
                }`}
                onClick={() => setSelectedArtifactId(artifact.id)}
              >
                <p className="font-mono text-xs">{artifact.path}</p>
                <p className="text-muted-foreground">
                  {artifact.artifact_type} · v{artifact.version} · {artifact.approval_status}
                </p>
                <p className="text-xs">Cases: {artifact.test_case_stable_ids.join(", ")}</p>
              </button>
            ))}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle className="text-base">Code & validation</CardTitle>
          </CardHeader>
          <CardContent>
            {selectedArtifact ? (
              <>
                {selectedArtifact.validations.map((validation) => (
                  <p
                    key={validation.id}
                    className={
                      validation.passed ? "text-sm text-green-700" : "text-sm text-destructive"
                    }
                  >
                    Validation {validation.passed ? "passed" : "failed"} (
                    {validation.errors.length} errors, {validation.warnings.length} warnings)
                  </p>
                ))}
                <pre className="mt-3 max-h-96 overflow-auto rounded bg-muted p-3 text-xs">
                  {selectedArtifact.content}
                </pre>
              </>
            ) : (
              <p className="text-sm text-muted-foreground">Select an artifact to inspect code.</p>
            )}
          </CardContent>
        </Card>
      </div>
    </div>
  );
}