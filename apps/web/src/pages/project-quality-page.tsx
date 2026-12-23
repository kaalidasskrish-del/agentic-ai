import { useCallback, useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";

import { ErrorState, LoadingState } from "@/components/feedback-states";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { ApiError, intelligenceApi, type QualityAssessmentDetail } from "@/lib/api";

export function ProjectQualityPage() {
  const { workspaceId = "", projectId = "" } = useParams();
  const [detail, setDetail] = useState<QualityAssessmentDetail | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const reload = useCallback(async () => {
    const runs = await intelligenceApi.listQualityAssessments(workspaceId, projectId);
    if (!runs[0]) {
      setDetail(null);
      return;
    }
    setDetail(
      await intelligenceApi.getQualityAssessment(workspaceId, projectId, runs[0].id),
    );
  }, [workspaceId, projectId]);

  useEffect(() => {
    void reload()
      .catch((err: unknown) => {
        setError(err instanceof ApiError ? err.message : "Unable to load quality data.");
      })
      .finally(() => setLoading(false));
  }, [reload]);

  if (loading) return <LoadingState title="Loading quality intelligence" />;
  if (error) {
    return <ErrorState title="Quality intelligence unavailable" description={error} />;
  }

  return (
    <div className="mx-auto max-w-5xl space-y-6">
      <div>
        <p className="text-sm text-muted-foreground">
          <Link className="hover:text-primary" to={`/w/${workspaceId}/projects/${projectId}`}>
            Project
          </Link>
        </p>
        <h1 className="text-2xl font-semibold">Quality intelligence</h1>
      </div>

      {!detail ? (
        <Card>
          <CardContent className="py-8 text-sm text-muted-foreground">
            No quality assessments yet. Run test executions to populate measured metrics.
          </CardContent>
        </Card>
      ) : (
        <>
          <Card>
            <CardHeader>
              <CardTitle className="text-base">Assessment summary</CardTitle>
            </CardHeader>
            <CardContent className="space-y-2 text-sm">
              <p>
                <span className="font-medium">Status:</span> {detail.run.status}
              </p>
              {detail.run.overall_score != null ? (
                <p>
                  <span className="font-medium">Composite score:</span>{" "}
                  {(detail.run.overall_score * 100).toFixed(1)}% (average of measured metrics
                  with data)
                </p>
              ) : (
                <p className="text-muted-foreground">Composite score not computed — insufficient measured data.</p>
              )}
              <p>{detail.run.narrative_summary}</p>
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle className="text-base">Measured metrics</CardTitle>
            </CardHeader>
            <CardContent className="space-y-4 text-sm">
              {detail.metrics.map((m) => (
                <div key={m.id} className="border-b pb-3 last:border-0">
                  <p className="font-medium">{m.metric_key}</p>
                  <p className="text-muted-foreground">{m.definition}</p>
                  <p>
                    Value: {m.value_text ?? m.value_numeric ?? "n/a"} · Completeness:{" "}
                    {(m.completeness * 100).toFixed(0)}% · {m.metric_kind}
                  </p>
                  <p className="text-xs text-muted-foreground">{m.calculation_method}</p>
                  <p>{m.explanation}</p>
                </div>
              ))}
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle className="text-base">Recommendations</CardTitle>
            </CardHeader>
            <CardContent className="space-y-3 text-sm">
              {detail.recommendations.length === 0 ? (
                <p className="text-muted-foreground">No recommendations for this period.</p>
              ) : (
                detail.recommendations.map((r) => (
                  <div key={r.id}>
                    <p className="font-medium">
                      [{r.priority}] {r.is_ai_generated ? "AI" : "Rule-based"}
                    </p>
                    <p>{r.text}</p>
                  </div>
                ))
              )}
            </CardContent>
          </Card>
        </>
      )}
    </div>
  );
}