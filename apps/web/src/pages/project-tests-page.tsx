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
  testEngineeringApi,
  workflowApi,
  type ProjectVersionDetail,
  type TestCaseRecord,
  type TestDatasetRecord,
  type TestSuiteRecord,
  type WorkflowRun,
} from "@/lib/api";

export function ProjectTestsPage() {
  const { workspaceId = "", projectId = "" } = useParams();
  const [searchParams, setSearchParams] = useSearchParams();
  const [versions, setVersions] = useState<ProjectVersionDetail[]>([]);
  const [suites, setSuites] = useState<TestSuiteRecord[]>([]);
  const [cases, setCases] = useState<TestCaseRecord[]>([]);
  const [datasets, setDatasets] = useState<TestDatasetRecord[]>([]);
  const [workflows, setWorkflows] = useState<WorkflowRun[]>([]);
  const [selectedCaseId, setSelectedCaseId] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [generating, setGenerating] = useState(false);
  const [approving, setApproving] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const selectedVersionId =
    searchParams.get("version") ?? versions[0]?.id ?? "";

  const pendingReviewRun = workflows.find(
    (run) =>
      run.project_version_id === selectedVersionId &&
      run.workflow_type === "test_engineering" &&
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
      setSuites([]);
      setCases([]);
      setDatasets([]);
      setWorkflows([]);
      return;
    }
    const [suiteList, caseList, datasetList, runList] = await Promise.all([
      testEngineeringApi.listSuites(workspaceId, projectId, versionId),
      testEngineeringApi.listCases(workspaceId, projectId, versionId),
      testEngineeringApi.listDatasets(workspaceId, projectId, versionId),
      workflowApi.listWorkflows(workspaceId, projectId),
    ]);
    setSuites(suiteList);
    setCases(caseList);
    setDatasets(datasetList);
    setWorkflows(runList.filter((run) => run.workflow_type === "test_engineering"));
  }, [workspaceId, projectId, searchParams]);

  useEffect(() => {
    let cancelled = false;
    void (async () => {
      try {
        await reload();
      } catch (err: unknown) {
        if (!cancelled) {
          setError(err instanceof ApiError ? err.message : "Unable to load tests.");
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
    setSelectedCaseId(null);
  }

  async function generateTests() {
    if (!selectedVersionId) return;
    setGenerating(true);
    setError(null);
    try {
      await testEngineeringApi.generate(workspaceId, projectId, selectedVersionId, {
        human_review_required: false,
      });
      await reload();
    } catch (err: unknown) {
      setError(err instanceof ApiError ? err.message : "Test generation failed.");
    } finally {
      setGenerating(false);
    }
  }

  async function approveDesign() {
    if (!pendingReviewRun) return;
    setApproving(true);
    try {
      await testEngineeringApi.approveTestDesign(
        workspaceId,
        projectId,
        pendingReviewRun.id,
      );
      await reload();
    } catch (err: unknown) {
      setError(err instanceof ApiError ? err.message : "Approval failed.");
    } finally {
      setApproving(false);
    }
  }

  const visibleDatasets = selectedCaseId
    ? datasets.filter((item) => item.test_case_id === selectedCaseId)
    : datasets;

  if (loading) {
    return <LoadingState title="Loading test engineering" />;
  }

  if (error && versions.length === 0) {
    return <ErrorState title="Unable to load tests" description={error} />;
  }

  return (
    <div className="mx-auto max-w-6xl space-y-6">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <p className="text-sm text-muted-foreground">
            <Link className="hover:text-primary" to={`/w/${workspaceId}/projects/${projectId}`}>
              Project
            </Link>
          </p>
          <h1 className="text-2xl font-semibold">Test engineering</h1>
          <p className="text-sm text-muted-foreground">
            Test Design and Test Data agents with requirement traceability.
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <Button variant="outline" asChild>
            <Link to={`/w/${workspaceId}/projects/${projectId}/requirements`}>
              Requirements
            </Link>
          </Button>
          <Button disabled={!selectedVersionId || generating} onClick={() => void generateTests()}>
            {generating ? "Generating…" : "Generate tests"}
          </Button>
          {pendingReviewRun ? (
            <Button variant="outline" disabled={approving} onClick={() => void approveDesign()}>
              {approving ? "Approving…" : "Approve test design"}
            </Button>
          ) : null}
        </div>
      </div>

      {error ? (
        <p className="text-sm text-destructive" role="alert">
          {error}
        </p>
      ) : null}

      {versions.length === 0 ? (
        <EmptyState title="No versions" description="Import a project and generate requirements first." />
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
                variant={version.id === selectedVersionId ? "default" : "outline"}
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
          <CardTitle className="text-base">Suites & scenarios ({suites.length})</CardTitle>
        </CardHeader>
        <CardContent className="space-y-3 text-sm">
          {suites.length === 0 ? (
            <p className="text-muted-foreground">No test suites yet.</p>
          ) : (
            suites.map((suite) => (
              <div key={suite.id} className="rounded-md border p-3">
                <p className="font-medium">
                  {suite.stable_id} — {suite.name}
                </p>
                {suite.scenarios.map((scenario) => (
                  <p key={scenario.id} className="mt-1 text-muted-foreground">
                    {scenario.stable_id}: {scenario.title} (req:{" "}
                    {scenario.requirement_stable_ids.join(", ")})
                  </p>
                ))}
              </div>
            ))
          )}
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle className="text-base">Test cases ({cases.length})</CardTitle>
        </CardHeader>
        <CardContent className="space-y-3">
          {cases.length === 0 ? (
            <p className="text-sm text-muted-foreground">Generate tests from requirements.</p>
          ) : (
            cases.map((testCase) => (
              <button
                key={testCase.id}
                type="button"
                className={`w-full rounded-md border p-3 text-left text-sm ${
                  selectedCaseId === testCase.id ? "border-primary" : ""
                }`}
                onClick={() =>
                  setSelectedCaseId(selectedCaseId === testCase.id ? null : testCase.id)
                }
              >
                <div className="flex flex-wrap gap-2">
                  <span className="font-mono text-xs">{testCase.stable_id}</span>
                  <span className="rounded bg-muted px-2 py-0.5 text-xs">{testCase.test_type}</span>
                  <span className="text-xs text-muted-foreground">{testCase.review_status}</span>
                </div>
                <p className="mt-1 font-medium">{testCase.title}</p>
                <p className="text-muted-foreground">
                  Requirements: {testCase.requirement_stable_ids.join(", ")}
                </p>
              </button>
            ))
          )}
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle className="text-base">
            Test data ({visibleDatasets.length}
            {selectedCaseId ? " for selected case" : ""})
          </CardTitle>
        </CardHeader>
        <CardContent className="space-y-3 text-sm">
          {visibleDatasets.length === 0 ? (
            <p className="text-muted-foreground">Datasets appear after Test Data agent runs.</p>
          ) : (
            visibleDatasets.map((dataset) => (
              <div key={dataset.id} className="rounded-md border p-3">
                <p className="font-medium">
                  {dataset.stable_id} — {dataset.label} ({dataset.dataset_kind})
                </p>
                <p className="text-muted-foreground">
                  Case {dataset.test_case_stable_id}; synthetic={String(dataset.is_synthetic)}
                </p>
                <pre className="mt-2 overflow-x-auto rounded bg-muted p-2 text-xs">
                  {JSON.stringify(dataset.payload, null, 2)}
                </pre>
              </div>
            ))
          )}
        </CardContent>
      </Card>
    </div>
  );
}