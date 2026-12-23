import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";

import {
  EmptyState,
  ErrorState,
  LoadingState,
} from "@/components/feedback-states";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { ApiError, importApi, type ProjectImport } from "@/lib/api";

type VersionSummary = {
  id: string;
  label: string;
  version_number: number;
  import_id: string;
  created_at: string;
};

export function ProjectImportHistoryPage() {
  const { workspaceId = "", projectId = "" } = useParams();
  const [imports, setImports] = useState<ProjectImport[]>([]);
  const [versions, setVersions] = useState<VersionSummary[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    void Promise.all([
      importApi.list(workspaceId, projectId),
      importApi.listVersions(workspaceId, projectId),
    ])
      .then(([importRows, versionRows]) => {
        setImports(importRows);
        setVersions(versionRows);
      })
      .catch((err: unknown) => {
        setError(
          err instanceof ApiError ? err.message : "Unable to load history.",
        );
      })
      .finally(() => setLoading(false));
  }, [workspaceId, projectId]);

  if (loading) return <LoadingState title="Loading import history" />;
  if (error)
    return <ErrorState title="History unavailable" description={error} />;
  if (imports.length === 0 && versions.length === 0) {
    return (
      <EmptyState
        title="No imports yet"
        description="Import source code to build version history and discovery records."
      />
    );
  }

  return (
    <div className="mx-auto max-w-4xl space-y-6">
      <div>
        <p className="text-sm text-muted-foreground">
          <Link to={`/w/${workspaceId}/projects/${projectId}`}>Project</Link>
        </p>
        <h1 className="text-2xl font-semibold">Import & version history</h1>
        <p className="text-sm text-muted-foreground">
          Each successful import creates a new immutable project version.
        </p>
      </div>
      <Card>
        <CardHeader>
          <CardTitle className="text-base">Project versions</CardTitle>
        </CardHeader>
        <CardContent className="space-y-2">
          {versions.length === 0 ? (
            <p className="text-sm text-muted-foreground">No versions yet.</p>
          ) : (
            versions.map((version) => (
              <div
                key={version.id}
                className="flex flex-wrap items-center justify-between gap-2 rounded-md border p-3 text-sm"
              >
                <div>
                  <p className="font-medium">{version.label}</p>
                  <p className="text-muted-foreground">
                    Created {new Date(version.created_at).toLocaleString()}
                  </p>
                </div>
                <Link
                  className="text-primary hover:underline"
                  to={`/w/${workspaceId}/projects/${projectId}/discovery?version=${version.id}`}
                >
                  View inventory
                </Link>
              </div>
            ))
          )}
        </CardContent>
      </Card>
      <Card>
        <CardHeader>
          <CardTitle className="text-base">Import attempts</CardTitle>
        </CardHeader>
        <CardContent className="space-y-2">
          {imports.map((row) => (
            <div
              key={row.id}
              className="flex flex-wrap items-center justify-between gap-2 rounded-md border p-3 text-sm"
            >
              <div>
                <p className="font-medium capitalize">
                  {row.source_type} — {row.status}
                </p>
                <p className="text-muted-foreground">{row.source_reference}</p>
                {row.retried_from_import_id ? (
                  <p className="text-xs text-muted-foreground">
                    Retry of import {row.retried_from_import_id.slice(0, 8)}…
                  </p>
                ) : null}
              </div>
              <Link
                className="text-primary hover:underline"
                to={`/w/${workspaceId}/projects/${projectId}/imports/${row.id}/progress`}
              >
                View progress
              </Link>
            </div>
          ))}
        </CardContent>
      </Card>
    </div>
  );
}