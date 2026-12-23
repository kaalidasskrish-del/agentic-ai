import { useCallback, useEffect, useMemo, useState } from "react";
import { Link, useParams } from "react-router-dom";

import { ErrorState, LoadingState } from "@/components/feedback-states";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import {
  ApiError,
  intelligenceApi,
  type FailureAnalysisDetail,
  type FailureFindingRecord,
} from "@/lib/api";

export function ProjectFailureAnalysisPage() {
  const { workspaceId = "", projectId = "" } = useParams();
  const [detail, setDetail] = useState<FailureAnalysisDetail | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [categoryFilter, setCategoryFilter] = useState<string>("all");
  const [severityFilter, setSeverityFilter] = useState<string>("all");

  const reload = useCallback(async () => {
    const runs = await intelligenceApi.listFailureAnalyses(workspaceId, projectId);
    if (!runs[0]) {
      setDetail(null);
      return;
    }
    const full = await intelligenceApi.getFailureAnalysis(
      workspaceId,
      projectId,
      runs[0].id,
    );
    setDetail(full);
  }, [workspaceId, projectId]);

  useEffect(() => {
    void reload()
      .catch((err: unknown) => {
        setError(err instanceof ApiError ? err.message : "Unable to load findings.");
      })
      .finally(() => setLoading(false));
  }, [reload]);

  const findings = useMemo(() => {
    if (!detail) return [];
    return detail.findings.filter((f) => {
      if (categoryFilter !== "all" && f.failure_category !== categoryFilter) return false;
      if (severityFilter !== "all" && f.severity !== severityFilter) return false;
      return true;
    });
  }, [detail, categoryFilter, severityFilter]);

  async function setReview(finding: FailureFindingRecord, review_status: string) {
    await intelligenceApi.updateFindingReview(
      workspaceId,
      projectId,
      finding.id,
      review_status,
    );
    await reload();
  }

  if (loading) return <LoadingState title="Loading failure analysis" />;
  if (error) {
    return (
      <ErrorState title="Failure analysis unavailable" description={error} />
    );
  }

  return (
    <div className="mx-auto max-w-5xl space-y-6">
      <div>
        <p className="text-sm text-muted-foreground">
          <Link
            className="hover:text-primary"
            to={`/w/${workspaceId}/projects/${projectId}`}
          >
            Project
          </Link>
        </p>
        <h1 className="text-2xl font-semibold">Failure analysis</h1>
      </div>
      <div className="flex flex-wrap gap-2">
        <select
          className="rounded border px-2 py-1 text-sm"
          value={categoryFilter}
          onChange={(e) => setCategoryFilter(e.target.value)}
        >
          <option value="all">All categories</option>
          {[...new Set(detail?.findings.map((f) => f.failure_category) ?? [])].map(
            (c) => (
              <option key={c} value={c}>
                {c}
              </option>
            ),
          )}
        </select>
        <select
          className="rounded border px-2 py-1 text-sm"
          value={severityFilter}
          onChange={(e) => setSeverityFilter(e.target.value)}
        >
          <option value="all">All severities</option>
          {["critical", "high", "medium", "low", "informational"].map((s) => (
            <option key={s} value={s}>
              {s}
            </option>
          ))}
        </select>
      </div>

      {!detail ? (
        <Card>
          <CardContent className="py-8 text-sm text-muted-foreground">
            No failure analysis runs yet. Complete a test execution to trigger the
            pipeline.
          </CardContent>
        </Card>
      ) : (
        findings.map((f) => (
          <Card key={f.id}>
            <CardHeader>
              <CardTitle className="text-base">
                {f.finding_stable_id} — {f.test_name}
              </CardTitle>
            </CardHeader>
            <CardContent className="space-y-2 text-sm">
              <p>
                <span className="font-medium">Category:</span> {f.failure_category}{" "}
                · <span className="font-medium">Severity:</span> {f.severity} ·{" "}
                <span className="font-medium">Confidence:</span>{" "}
                {(f.confidence_score * 100).toFixed(0)}%
              </p>
              <p>{f.explanation}</p>
              <p>
                <span className="font-medium">Hypothesis:</span>{" "}
                {f.root_cause_hypothesis}
                {f.is_confirmed_defect ? " (evidence-strong)" : " (not confirmed)"}
              </p>
              <p>
                <span className="font-medium">Recommended action:</span>{" "}
                {f.recommended_action}
              </p>
              <p className="text-muted-foreground">
                Evidence: {f.evidence_refs.join(", ") || "none"}
              </p>
              <p>
                <Link
                  className="text-primary hover:underline"
                  to={`/w/${workspaceId}/projects/${projectId}/executions`}
                >
                  Execution {f.execution_run_id.slice(0, 8)}…
                </Link>
              </p>
              <div className="flex gap-2 pt-2">
                <Button
                  size="sm"
                  variant="outline"
                  onClick={() => void setReview(f, "accepted")}
                >
                  Accept
                </Button>
                <Button
                  size="sm"
                  variant="outline"
                  onClick={() => void setReview(f, "resolved")}
                >
                  Resolve
                </Button>
              </div>
            </CardContent>
          </Card>
        ))
      )}
    </div>
  );
}