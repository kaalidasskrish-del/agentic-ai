import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";

import {
  EmptyState,
  ErrorState,
  LoadingState,
} from "@/components/feedback-states";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { ApiError, importApi, type ProjectVersionDetail } from "@/lib/api";

export function ProjectDiscoveryPage() {
  const { workspaceId = "", projectId = "" } = useParams();
  const [versions, setVersions] = useState<ProjectVersionDetail[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    void importApi
      .listVersions(workspaceId, projectId)
      .then(async (items) => {
        if (items.length === 0) {
          setVersions([]);
          return;
        }
        const latest = items[0];
        const detail = await importApi.getVersion(
          workspaceId,
          projectId,
          latest.id,
        );
        setVersions([detail]);
      })
      .catch((err: unknown) => {
        setError(
          err instanceof ApiError ? err.message : "Unable to load discovery.",
        );
      })
      .finally(() => setLoading(false));
  }, [workspaceId, projectId]);

  if (loading) return <LoadingState title="Loading discovery" />;
  if (error)
    return <ErrorState title="Discovery unavailable" description={error} />;
  const latest = versions[0];
  if (!latest) {
    return (
      <EmptyState
        title="No discovery yet"
        description="Import a repository to generate a technical inventory."
      />
    );
  }

  const grouped = latest.findings.reduce<
    Record<string, typeof latest.findings>
  >((acc, item) => {
    acc[item.category] = acc[item.category] ?? [];
    acc[item.category].push(item);
    return acc;
  }, {});

  return (
    <div className="mx-auto max-w-4xl space-y-6">
      <div>
        <p className="text-sm text-muted-foreground">
          <Link to={`/w/${workspaceId}/projects/${projectId}`}>Project</Link>
        </p>
        <h1 className="text-2xl font-semibold">Technical inventory</h1>
        <p className="text-sm text-muted-foreground">
          Version {latest.label} — evidence-based findings from static analysis.
        </p>
      </div>
      {Object.entries(grouped).map(([category, items]) => (
        <Card key={category}>
          <CardHeader>
            <CardTitle className="text-base capitalize">
              {category.replace("_", " ")}
            </CardTitle>
          </CardHeader>
          <CardContent className="space-y-3">
            {items.map((item) => (
              <div key={item.id} className="rounded-md border p-3 text-sm">
                <p className="font-medium">{item.title}</p>
                {item.value ? (
                  <p className="text-muted-foreground">{item.value}</p>
                ) : null}
                <p className="text-xs text-muted-foreground">
                  {item.confidence} via {item.detection_method}
                  {item.source_file ? ` — ${item.source_file}` : ""}
                </p>
              </div>
            ))}
          </CardContent>
        </Card>
      ))}
    </div>
  );
}
