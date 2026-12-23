import { useState } from "react";
import { useNavigate } from "react-router-dom";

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
import { ApiError, workspaceApi } from "@/lib/api";

export function WorkspaceCreatePage() {
  const navigate = useNavigate();
  const [name, setName] = useState("");
  const [description, setDescription] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  async function onSubmit(event: React.FormEvent) {
    event.preventDefault();
    setSubmitting(true);
    setError(null);
    try {
      const workspace = await workspaceApi.create({
        name,
        description: description || undefined,
      });
      localStorage.setItem("stp_active_workspace_id", workspace.id);
      void navigate(`/w/${workspace.id}/projects`);
    } catch (err) {
      setError(
        err instanceof ApiError ? err.message : "Unable to create workspace.",
      );
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="mx-auto max-w-lg">
      <Card>
        <CardHeader>
          <CardTitle>Create a workspace</CardTitle>
          <CardDescription>
            Workspaces keep your projects and team members organized in one
            place.
          </CardDescription>
        </CardHeader>
        <CardContent>
          <form
            className="space-y-4"
            onSubmit={(event) => void onSubmit(event)}
          >
            <div className="space-y-2">
              <Label htmlFor="workspaceName">Workspace name</Label>
              <Input
                id="workspaceName"
                required
                value={name}
                onChange={(event) => setName(event.target.value)}
              />
            </div>
            <div className="space-y-2">
              <Label htmlFor="workspaceDescription">Description</Label>
              <Input
                id="workspaceDescription"
                value={description}
                onChange={(event) => setDescription(event.target.value)}
              />
            </div>
            {error ? (
              <ErrorState
                title="Workspace creation failed"
                description={error}
              />
            ) : null}
            <Button type="submit" disabled={submitting}>
              {submitting ? "Creating…" : "Create workspace"}
            </Button>
          </form>
        </CardContent>
      </Card>
    </div>
  );
}
