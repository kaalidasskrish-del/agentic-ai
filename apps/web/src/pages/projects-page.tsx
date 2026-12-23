import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";

import {
  EmptyState,
  ErrorState,
  LoadingState,
} from "@/components/feedback-states";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { ApiError, projectApi, type Project } from "@/lib/api";

export function ProjectsPage() {
  const { workspaceId = "" } = useParams();
  const [projects, setProjects] = useState<Project[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    void projectApi
      .list(workspaceId)
      .then((response) => setProjects(response.items))
      .catch((err: unknown) => {
        setError(
          err instanceof ApiError ? err.message : "Unable to load projects.",
        );
      })
      .finally(() => setLoading(false));
  }, [workspaceId]);

  if (loading) {
    return <LoadingState title="Loading projects" />;
  }
  if (error) {
    return <ErrorState title="Unable to load projects" description={error} />;
  }

  return (
    <div className="mx-auto max-w-5xl space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight">Projects</h1>
          <p className="mt-1 text-sm text-muted-foreground">
            Create and manage quality engineering projects for this workspace.
          </p>
        </div>
        <Button asChild>
          <Link to={`/w/${workspaceId}/projects/new`}>New project</Link>
        </Button>
      </div>
      {projects.length === 0 ? (
        <div className="space-y-4">
          <EmptyState
            title="No projects yet"
            description="Create your first project to capture the application you want to test."
          />
          <Button asChild>
            <Link to={`/w/${workspaceId}/projects/new`}>Create project</Link>
          </Button>
        </div>
      ) : (
        <div className="grid gap-4 md:grid-cols-2">
          {projects.map((project) => (
            <Card key={project.id}>
              <CardHeader>
                <CardTitle className="text-base">
                  <Link
                    className="hover:text-primary"
                    to={`/w/${workspaceId}/projects/${project.id}`}
                  >
                    {project.name}
                  </Link>
                </CardTitle>
              </CardHeader>
              <CardContent className="space-y-2 text-sm text-muted-foreground">
                <p>{project.description || "No description yet."}</p>
                <p>Status: {project.status}</p>
                {project.primary_language ? (
                  <p>Primary language: {project.primary_language}</p>
                ) : null}
              </CardContent>
            </Card>
          ))}
        </div>
      )}
    </div>
  );
}
