import { useEffect, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";

import { ErrorState, LoadingState } from "@/components/feedback-states";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { ApiError, importApi, type ProjectImport } from "@/lib/api";

export function ImportProgressPage() {
  const navigate = useNavigate();
  const { workspaceId = "", projectId = "", importId = "" } = useParams();
  const [row, setRow] = useState<ProjectImport | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    const poll = () => {
      void importApi
        .get(workspaceId, projectId, importId)
        .then((item) => {
          if (!cancelled) setRow(item);
        })
        .catch((err: unknown) => {
          if (!cancelled) {
            setError(
              err instanceof ApiError ? err.message : "Unable to load import.",
            );
          }
        });
    };
    poll();
    const timer = window.setInterval(poll, 2000);
    return () => {
      cancelled = true;
      window.clearInterval(timer);
    };
  }, [workspaceId, projectId, importId]);

  if (!row && !error) {
    return <LoadingState title="Loading import status" />;
  }
  if (error && !row) {
    return <ErrorState title="Import unavailable" description={error} />;
  }
  if (!row) {
    return (
      <ErrorState title="Import unavailable" description="Import not found." />
    );
  }

  const done =
    row.status === "completed" ||
    row.status === "failed" ||
    row.status === "cancelled";

  return (
    <div className="mx-auto max-w-2xl space-y-6">
      <div>
        <p className="text-sm text-muted-foreground">
          <Link to={`/w/${workspaceId}/projects/${projectId}/import`}>
            Import
          </Link>
        </p>
        <h1 className="text-2xl font-semibold">Import progress</h1>
      </div>
      <Card>
        <CardHeader>
          <CardTitle className="text-base capitalize">{row.status}</CardTitle>
        </CardHeader>
        <CardContent className="space-y-2 text-sm">
          <p>
            <span className="font-medium">Step:</span> {row.progress_step}
          </p>
          <p>{row.progress_message}</p>
          {row.failure_message ? (
            <p className="text-destructive">{row.failure_message}</p>
          ) : null}
          {row.status === "failed" || row.status === "cancelled" ? (
            <Button
              onClick={() => {
                void importApi
                  .retry(workspaceId, projectId, importId)
                  .then((next) => {
                    void navigate(
                      `/w/${workspaceId}/projects/${projectId}/imports/${next.id}/progress`,
                    );
                  })
                  .catch((err: unknown) => {
                    setError(
                      err instanceof ApiError
                        ? err.message
                        : "Unable to retry import.",
                    );
                  });
              }}
            >
              Retry import
            </Button>
          ) : null}
          {!done ? (
            <Button
              variant="outline"
              onClick={() => {
                void importApi
                  .cancel(workspaceId, projectId, importId)
                  .then(setRow);
              }}
            >
              Cancel import
            </Button>
          ) : null}
          {row.status === "completed" ? (
            <Button asChild>
              <Link to={`/w/${workspaceId}/projects/${projectId}/discovery`}>
                View discovery results
              </Link>
            </Button>
          ) : null}
        </CardContent>
      </Card>
    </div>
  );
}
