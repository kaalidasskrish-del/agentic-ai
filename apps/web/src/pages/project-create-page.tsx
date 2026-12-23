import { useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";

import { ErrorState } from "@/components/feedback-states";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { ApiError, projectApi } from "@/lib/api";

export function ProjectCreatePage() {
  const { workspaceId = "" } = useParams();
  const navigate = useNavigate();
  const [name, setName] = useState("");
  const [description, setDescription] = useState("");
  const [primaryLanguage, setPrimaryLanguage] = useState("");
  const [tags, setTags] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  async function onSubmit(event: React.FormEvent) {
    event.preventDefault();
    setSubmitting(true);
    setError(null);
    try {
      const project = await projectApi.create(workspaceId, {
        name,
        description: description || undefined,
        primary_language: primaryLanguage || undefined,
        technology_tags: tags
          .split(",")
          .map((tag) => tag.trim())
          .filter(Boolean),
      });
      void navigate(`/w/${workspaceId}/projects/${project.id}`);
    } catch (err) {
      setError(
        err instanceof ApiError ? err.message : "Unable to create project.",
      );
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="mx-auto max-w-2xl">
      <Card>
        <CardHeader>
          <CardTitle>Create project</CardTitle>
          <CardDescription>
            Record the product you plan to test. Repository import arrives in a
            later task.
          </CardDescription>
        </CardHeader>
        <CardContent>
          <form
            className="space-y-4"
            onSubmit={(event) => void onSubmit(event)}
          >
            <div className="space-y-2">
              <Label htmlFor="projectName">Project name</Label>
              <Input
                id="projectName"
                required
                value={name}
                onChange={(event) => setName(event.target.value)}
              />
            </div>
            <div className="space-y-2">
              <Label htmlFor="projectDescription">Description</Label>
              <Input
                id="projectDescription"
                value={description}
                onChange={(event) => setDescription(event.target.value)}
              />
            </div>
            <div className="space-y-2">
              <Label htmlFor="primaryLanguage">Primary language</Label>
              <Input
                id="primaryLanguage"
                placeholder="TypeScript, Java, Python…"
                value={primaryLanguage}
                onChange={(event) => setPrimaryLanguage(event.target.value)}
              />
            </div>
            <div className="space-y-2">
              <Label htmlFor="technologyTags">Technology tags</Label>
              <Input
                id="technologyTags"
                placeholder="react, postgres, fastapi"
                value={tags}
                onChange={(event) => setTags(event.target.value)}
              />
              <p className="text-xs text-muted-foreground">
                Comma-separated list.
              </p>
            </div>
            {error ? (
              <ErrorState title="Project creation failed" description={error} />
            ) : null}
            <div className="flex gap-2">
              <Button type="submit" disabled={submitting}>
                {submitting ? "Creating…" : "Create project"}
              </Button>
              <Button variant="outline" asChild>
                <Link to={`/w/${workspaceId}/projects`}>Cancel</Link>
              </Button>
            </div>
          </form>
        </CardContent>
      </Card>
    </div>
  );
}
