import { useCallback, useEffect, useState } from "react";
import { Link, useParams, useSearchParams } from "react-router-dom";

import {
  EmptyState,
  ErrorState,
  LoadingState,
} from "@/components/feedback-states";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import {
  ApiError,
  importApi,
  workflowApi,
  type ProjectVersionDetail,
  type RequirementRecord,
  type WorkflowRun,
} from "@/lib/api";

export function ProjectRequirementsPage() {
  const { workspaceId = "", projectId = "" } = useParams();
  const [searchParams, setSearchParams] = useSearchParams();
  const [versions, setVersions] = useState<ProjectVersionDetail[]>([]);
  const [requirements, setRequirements] = useState<RequirementRecord[]>([]);
  const [workflows, setWorkflows] = useState<WorkflowRun[]>([]);
  const [aiConfigured, setAiConfigured] = useState<boolean | null>(null);
  const [loading, setLoading] = useState(true);
  const [analyzing, setAnalyzing] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const selectedVersionId =
    searchParams.get("version") ?? versions[0]?.id ?? "";

  const reload = useCallback(async () => {
    const status = await workflowApi.aiStatus();
    setAiConfigured(status.configured);
    const versionList = await importApi.listVersions(workspaceId, projectId);
    setVersions(versionList);
    const versionId =
      searchParams.get("version") && versionList.some((v) => v.id === searchParams.get("version"))
        ? (searchParams.get("version") as string)
        : versionList[0]?.id ?? "";
    if (versionId) {
      const [reqs, runs] = await Promise.all([
        workflowApi.listRequirements(workspaceId, projectId, versionId),
        workflowApi.listWorkflows(workspaceId, projectId),
      ]);
      setRequirements(reqs);
      setWorkflows(
        runs.filter((run) => run.project_version_id === versionId),
      );
    } else {
      setRequirements([]);
      setWorkflows([]);
    }
  }, [workspaceId, projectId, searchParams]);

  useEffect(() => {
    let cancelled = false;
    void (async () => {
      try {
        await reload();
      } catch (err: unknown) {
        if (!cancelled) {
          setError(
            err instanceof ApiError
              ? err.message
              : "Unable to load requirements.",
          );
        }
      } finally {
        if (!cancelled) setLoading(false);
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [reload]);

  function selectVersion(versionId: string) {
    setSearchParams({ version: versionId });
  }

  async function runAnalysis() {
    if (!selectedVersionId) return;
    setAnalyzing(true);
    setError(null);
    try {
      await workflowApi.analyzeRequirements(
        workspaceId,
        projectId,
        selectedVersionId,
      );
      await reload();
    } catch (err: unknown) {
      setError(
        err instanceof ApiError ? err.message : "Requirement analysis failed.",
      );
    } finally {
      setAnalyzing(false);
    }
  }

  if (loading) {
    return <LoadingState title="Loading requirements" />;
  }

  if (error && versions.length === 0) {
    return (
      <ErrorState title="Unable to load requirements" description={error} />
    );
  }

  return (
    <div className="mx-auto max-w-5xl space-y-6">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <p className="text-sm text-muted-foreground">
            <Link
              className="hover:text-primary"
              to={`/w/${workspaceId}/projects/${projectId}`}
            >
              Project
            </Link>
          </p>
          <h1 className="text-2xl font-semibold">Requirements</h1>
          <p className="text-sm text-muted-foreground">
            AI-extracted requirements with discovery source traceability.
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <Button variant="outline" asChild>
            <Link to={`/w/${workspaceId}/projects/${projectId}/discovery`}>
              Discovery
            </Link>
          </Button>
          <Button
            disabled={
              !selectedVersionId || analyzing || aiConfigured === false
            }
            onClick={() => {
              void runAnalysis();
            }}
          >
            {analyzing ? "Analyzing…" : "Analyze version"}
          </Button>
        </div>
      </div>

      {aiConfigured === false ? (
        <Card className="border-amber-200 bg-amber-50">
          <CardContent className="pt-4 text-sm text-amber-900">
            AI provider is not configured. Set STP_AI_PROVIDER and STP_OPENAI_API_KEY
            on the API and worker before running analysis.
          </CardContent>
        </Card>
      ) : null}

      {error ? (
        <p className="text-sm text-destructive" role="alert">
          {error}
        </p>
      ) : null}

      {versions.length === 0 ? (
        <EmptyState
          title="No imported versions"
          description="Import a project version and run discovery first."
        />
      ) : (
        <Card>
          <CardHeader>
            <CardTitle className="text-base">Version</CardTitle>
          </CardHeader>
          <CardContent className="flex flex-wrap gap-2">
            {versions.map((version) => (
              <Button
                key={version.id}
                size="sm"
                variant={
                  version.id === selectedVersionId ? "default" : "outline"
                }
                onClick={() => selectVersion(version.id)}
              >
                {version.label}
              </Button>
            ))}
          </CardContent>
        </Card>
      )}

      <Card>
        <CardHeader>
          <CardTitle className="text-base">Execution history</CardTitle>
        </CardHeader>
        <CardContent className="space-y-2 text-sm">
          {workflows.length === 0 ? (
            <p className="text-muted-foreground">No analysis runs yet.</p>
          ) : (
            workflows.map((run) => (
              <div
                key={run.id}
                className="flex flex-wrap items-center justify-between gap-2 rounded-md border p-3"
              >
                <div>
                  <p className="font-medium">{run.status}</p>
                  <p className="text-muted-foreground">
                    {run.created_at}
                    {run.failure_message ? ` — ${run.failure_message}` : ""}
                  </p>
                </div>
                <p className="text-xs text-muted-foreground">{run.id}</p>
              </div>
            ))
          )}
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle className="text-base">
            Requirements ({requirements.length})
          </CardTitle>
        </CardHeader>
        <CardContent className="space-y-4">
          {requirements.length === 0 ? (
            <p className="text-sm text-muted-foreground">
              Run analysis on this version to generate requirements.
            </p>
          ) : (
            requirements.map((req) => (
              <div key={req.id} className="rounded-md border p-4 text-sm">
                <div className="flex flex-wrap items-center gap-2">
                  <span className="font-mono text-xs">{req.stable_id}</span>
                  <span className="rounded bg-muted px-2 py-0.5 text-xs">
                    {req.category}
                  </span>
                  <span className="rounded bg-muted px-2 py-0.5 text-xs">
                    {req.priority}
                  </span>
                  <span
                    className={
                      req.is_inferred
                        ? "text-xs text-amber-700"
                        : "text-xs text-green-700"
                    }
                  >
                    {req.confidence}
                  </span>
                </div>
                <p className="mt-2">{req.description}</p>
                <p className="mt-2 text-muted-foreground">
                  <span className="font-medium">Source:</span>{" "}
                  {req.source_reference}
                </p>
                {req.acceptance_criteria.length > 0 ? (
                  <ul className="mt-2 list-disc pl-5 text-muted-foreground">
                    {req.acceptance_criteria.map((item) => (
                      <li key={item}>{item}</li>
                    ))}
                  </ul>
                ) : null}
              </div>
            ))
          )}
        </CardContent>
      </Card>
    </div>
  );
}