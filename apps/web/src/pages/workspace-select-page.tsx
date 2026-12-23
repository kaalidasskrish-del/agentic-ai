import { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";

import {
  EmptyState,
  ErrorState,
  LoadingState,
} from "@/components/feedback-states";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { ApiError, workspaceApi, type Workspace } from "@/lib/api";

export function WorkspaceSelectPage() {
  const navigate = useNavigate();
  const [workspaces, setWorkspaces] = useState<Workspace[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    void workspaceApi
      .list()
      .then((items) => {
        setWorkspaces(items);
        if (items.length === 0) {
          void navigate("/workspaces/new", { replace: true });
        }
      })
      .catch((err: unknown) => {
        setError(
          err instanceof ApiError ? err.message : "Unable to load workspaces.",
        );
      })
      .finally(() => setLoading(false));
  }, [navigate]);

  if (loading) {
    return <LoadingState title="Loading workspaces" />;
  }
  if (error) {
    return <ErrorState title="Unable to load workspaces" description={error} />;
  }

  return (
    <div className="mx-auto max-w-2xl space-y-6">
      <div>
        <h1 className="text-2xl font-semibold">Choose a workspace</h1>
        <p className="mt-1 text-sm text-muted-foreground">
          Select where you want to continue working.
        </p>
      </div>
      {workspaces.length === 0 ? (
        <EmptyState
          title="No workspaces yet"
          description="Create a workspace to start managing projects."
        />
      ) : (
        <div className="grid gap-3">
          {workspaces.map((workspace) => (
            <Card key={workspace.id}>
              <CardHeader className="flex flex-row items-center justify-between">
                <div>
                  <CardTitle className="text-base">{workspace.name}</CardTitle>
                  <p className="text-sm text-muted-foreground">
                    {workspace.description || "No description"}
                  </p>
                </div>
                <Button
                  onClick={() => {
                    localStorage.setItem(
                      "stp_active_workspace_id",
                      workspace.id,
                    );
                    void navigate(`/w/${workspace.id}/projects`);
                  }}
                >
                  Open
                </Button>
              </CardHeader>
              <CardContent className="text-xs text-muted-foreground">
                Slug: {workspace.slug}
              </CardContent>
            </Card>
          ))}
        </div>
      )}
      <Button variant="outline" asChild>
        <Link to="/workspaces/new">Create another workspace</Link>
      </Button>
    </div>
  );
}
