import { useCallback, useEffect, useState } from "react";
import { Link, useParams, useSearchParams } from "react-router-dom";

import { LoadingState } from "@/components/feedback-states";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import {
  ApiError,
  automationApi,
  executionApi,
  importApi,
  type AutomationProject,
  type ExecutionDetail,
  type ExecutionRunRecord,
} from "@/lib/api";

export function ProjectExecutionsPage() {
  const { workspaceId = "", projectId = "" } = useParams();
  const [searchParams] = useSearchParams();
  const [runs, setRuns] = useState<ExecutionRunRecord[]>([]);
  const [detail, setDetail] = useState<ExecutionDetail | null>(null);
  const [projects, setProjects] = useState<AutomationProject[]>([]);
  const [targetUrl, setTargetUrl] = useState("http://127.0.0.1:8000");
  const [loading, setLoading] = useState(true);
  const [starting, setStarting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const versionId = searchParams.get("version") ?? "";

  const reload = useCallback(async () => {
    const runList = await executionApi.list(workspaceId, projectId);
    setRuns(runList);
    if (versionId) {
      const projectList = await automationApi.listProjects(
        workspaceId,
        projectId,
        versionId,
      );
      setProjects(projectList.filter((p) => p.status === "approved"));
    } else {
      const versions = await importApi.listVersions(workspaceId, projectId);
      const first = versions[0]?.id;
      if (first) {
        const projectList = await automationApi.listProjects(
          workspaceId,
          projectId,
          first,
        );
        setProjects(projectList.filter((p) => p.status === "approved"));
      }
    }
    if (runList[0]) {
      const full = await executionApi.get(workspaceId, projectId, runList[0].id);
      setDetail(full);
    }
  }, [workspaceId, projectId, versionId]);

  useEffect(() => {
    void reload()
      .catch((err: unknown) => {
        setError(err instanceof ApiError ? err.message : "Unable to load executions.");
      })
      .finally(() => setLoading(false));
  }, [reload]);

  async function startRun() {
    const approved = projects[0];
    if (!approved) {
      setError("Approve an automation project before executing tests.");
      return;
    }
    setStarting(true);
    setError(null);
    try {
      const created = await executionApi.start(workspaceId, projectId, {
        automation_project_id: approved.id,
        target_base_url: targetUrl,
      });
      setDetail(created);
      await reload();
    } catch (err: unknown) {
      setError(err instanceof ApiError ? err.message : "Failed to start execution.");
    } finally {
      setStarting(false);
    }
  }

  async function openRun(runId: string) {
    const full = await executionApi.get(workspaceId, projectId, runId);
    setDetail(full);
  }

  if (loading) return <LoadingState title="Loading executions" />;

  return (
    <div className="mx-auto flex max-w-5xl flex-col gap-6 p-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-semibold">Test execution</h1>
          <p className="text-muted-foreground text-sm">
            Run approved automation against a real target URL.
          </p>
        </div>
        <Button variant="outline" asChild>
          <Link to={`/w/${workspaceId}/projects/${projectId}/automation`}>
            Automation
          </Link>
        </Button>
      </div>

      {error ? <p className="text-destructive text-sm">{error}</p> : null}

      <Card>
        <CardHeader>
          <CardTitle>Start execution</CardTitle>
        </CardHeader>
        <CardContent className="flex flex-col gap-3 sm:flex-row sm:items-end">
          <div className="flex-1 space-y-1">
            <label className="text-sm font-medium" htmlFor="target-url">
              Target base URL
            </label>
            <Input
              id="target-url"
              value={targetUrl}
              onChange={(e) => setTargetUrl(e.target.value)}
            />
          </div>
          <Button onClick={() => void startRun()} disabled={starting}>
            {starting ? "Starting…" : "Execute"}
          </Button>
        </CardContent>
      </Card>

      <div className="grid gap-4 md:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle>History</CardTitle>
          </CardHeader>
          <CardContent className="space-y-2">
            {runs.length === 0 ? (
              <p className="text-muted-foreground text-sm">No executions yet.</p>
            ) : (
              runs.map((run) => (
                <button
                  key={run.id}
                  type="button"
                  className="hover:bg-muted w-full rounded-md border px-3 py-2 text-left text-sm"
                  onClick={() => void openRun(run.id)}
                >
                  <div className="font-medium">{run.status}</div>
                  <div className="text-muted-foreground truncate">{run.target_base_url}</div>
                </button>
              ))
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Details</CardTitle>
          </CardHeader>
          <CardContent className="space-y-3 text-sm">
            {!detail ? (
              <p className="text-muted-foreground">Select a run to inspect results.</p>
            ) : (
              <>
                <p>
                  Status: <strong>{detail.run.status}</strong> ({detail.run.runner_mode})
                </p>
                {detail.run.failure_message ? (
                  <p className="text-destructive">{detail.run.failure_message}</p>
                ) : null}
                <div>
                  <p className="font-medium">Test results</p>
                  <ul className="mt-1 space-y-1">
                    {detail.results.map((r) => (
                      <li key={r.id}>
                        {r.status}: {r.test_name}
                      </li>
                    ))}
                  </ul>
                </div>
                <div>
                  <p className="font-medium">Evidence</p>
                  <ul className="mt-1 space-y-1">
                    {detail.artifacts.map((a) => (
                      <li key={a.id}>
                        {a.evidence_type}
                        {a.download_url ? (
                          <>
                            {" — "}
                            <a href={a.download_url} target="_blank" rel="noreferrer">
                              Download
                            </a>
                          </>
                        ) : null}
                      </li>
                    ))}
                  </ul>
                </div>
              </>
            )}
          </CardContent>
        </Card>
      </div>
    </div>
  );
}