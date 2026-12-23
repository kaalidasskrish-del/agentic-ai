import { useEffect, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";

import { ErrorState, LoadingState } from "@/components/feedback-states";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { ApiError, projectApi, type Project } from "@/lib/api";

export function ProjectDetailPage() {
  const { workspaceId = "", projectId = "" } = useParams();
  const navigate = useNavigate();
  const [project, setProject] = useState<Project | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [archiving, setArchiving] = useState(false);

  useEffect(() => {
    void projectApi
      .get(workspaceId, projectId)
      .then(setProject)
      .catch((err: unknown) => {
        setError(
          err instanceof ApiError ? err.message : "Unable to load project.",
        );
      })
      .finally(() => setLoading(false));
  }, [workspaceId, projectId]);

  async function archiveProject() {
    if (
      !window.confirm(
        "Archive this project? You can still view it when archived items are shown.",
      )
    ) {
      return;
    }
    setArchiving(true);
    try {
      const updated = await projectApi.archive(workspaceId, projectId);
      setProject(updated);
    } catch (err) {
      setError(
        err instanceof ApiError ? err.message : "Unable to archive project.",
      );
    } finally {
      setArchiving(false);
    }
  }

  if (loading) {
    return <LoadingState title="Loading project" />;
  }
  if (error || !project) {
    return (
      <ErrorState
        title="Unable to load project"
        description={error ?? "Project not found."}
      />
    );
  }

  return (
    <div className="mx-auto max-w-3xl space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <p className="text-sm text-muted-foreground">
            <Link
              className="hover:text-primary"
              to={`/w/${workspaceId}/projects`}
            >
              Projects
            </Link>
          </p>
          <h1 className="text-2xl font-semibold">{project.name}</h1>
        </div>
        <div className="flex gap-2">
          <Button variant="default" asChild>
            <Link to={`/w/${workspaceId}/projects/${projectId}/import`}>
              Import code
            </Link>
          </Button>
          <Button variant="outline" asChild>
            <Link to={`/w/${workspaceId}/projects/${projectId}/discovery`}>
              Technical inventory
            </Link>
          </Button>
          <Button variant="outline" asChild>
            <Link to={`/w/${workspaceId}/projects/${projectId}/requirements`}>
              Requirements
            </Link>
          </Button>
          <Button variant="outline" asChild>
            <Link to={`/w/${workspaceId}/projects/${projectId}/tests`}>
              Test engineering
            </Link>
          </Button>
          <Button variant="outline" asChild>
            <Link to={`/w/${workspaceId}/projects/${projectId}/automation`}>
              Automation
            </Link>
          </Button>
          <Button variant="outline" asChild>
            <Link to={`/w/${workspaceId}/projects/${projectId}/executions`}>
              Executions
            </Link>
          </Button>
          <Button variant="outline" asChild>
            <Link to={`/w/${workspaceId}/projects/${projectId}/failure-analysis`}>
              Failure analysis
            </Link>
          </Button>
          <Button variant="outline" asChild>
            <Link to={`/w/${workspaceId}/projects/${projectId}/quality`}>
              Quality intelligence
            </Link>
          </Button>
          <Button variant="outline" asChild>
            <Link to={`/w/${workspaceId}/projects/${projectId}/history`}>
              Import history
            </Link>
          </Button>
          {project.status === "active" ? (
            <Button
              variant="outline"
              disabled={archiving}
              onClick={() => {
                void archiveProject();
              }}
            >
              {archiving ? "Archiving…" : "Archive project"}
            </Button>
          ) : null}
        </div>
        {project.status !== "active" ? (
          <Button
            variant="outline"
            onClick={() => {
              void navigate(`/w/${workspaceId}/projects`);
            }}
          >
            Back to projects
          </Button>
        ) : null}
      </div>
      <Card>
        <CardHeader>
          <CardTitle className="text-base">Overview</CardTitle>
        </CardHeader>
        <CardContent className="space-y-3 text-sm">
          <p>{project.description || "No description provided."}</p>
          <p>
            <span className="font-medium">Status:</span> {project.status}
          </p>
          <p>
            <span className="font-medium">Slug:</span> {project.slug}
          </p>
          {project.primary_language ? (
            <p>
              <span className="font-medium">Primary language:</span>{" "}
              {project.primary_language}
            </p>
          ) : null}
          {project.technology_tags.length > 0 ? (
            <p>
              <span className="font-medium">Technology tags:</span>{" "}
              {project.technology_tags.join(", ")}
            </p>
          ) : null}
        </CardContent>
      </Card>
    </div>
  );
}
