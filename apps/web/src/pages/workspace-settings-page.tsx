import { useEffect, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";

import { ErrorState, LoadingState } from "@/components/feedback-states";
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
import { ApiError, workspaceApi, type Workspace } from "@/lib/api";

export function WorkspaceSettingsPage() {
  const { workspaceId = "" } = useParams();
  const navigate = useNavigate();
  const [workspace, setWorkspace] = useState<Workspace | null>(null);
  const [name, setName] = useState("");
  const [description, setDescription] = useState("");
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);

  useEffect(() => {
    void workspaceApi
      .get(workspaceId)
      .then((item) => {
        setWorkspace(item);
        setName(item.name);
        setDescription(item.description ?? "");
      })
      .catch((err: unknown) => {
        setError(
          err instanceof ApiError ? err.message : "Unable to load workspace.",
        );
      })
      .finally(() => setLoading(false));
  }, [workspaceId]);

  async function save(event: React.FormEvent) {
    event.preventDefault();
    setSaving(true);
    setError(null);
    setMessage(null);
    try {
      const updated = await workspaceApi.update(workspaceId, {
        name,
        description,
      });
      setWorkspace(updated);
      setMessage("Workspace settings saved.");
    } catch (err) {
      setError(
        err instanceof ApiError ? err.message : "Unable to save settings.",
      );
    } finally {
      setSaving(false);
    }
  }

  async function deleteWorkspace() {
    if (
      !window.confirm(
        "Delete this workspace and all projects? This cannot be undone.",
      )
    ) {
      return;
    }
    try {
      await workspaceApi.delete(workspaceId);
      localStorage.removeItem("stp_active_workspace_id");
      void navigate("/workspaces/select");
    } catch (err) {
      setError(
        err instanceof ApiError ? err.message : "Unable to delete workspace.",
      );
    }
  }

  if (loading) {
    return <LoadingState title="Loading workspace settings" />;
  }
  if (error && !workspace) {
    return <ErrorState title="Unable to load workspace" description={error} />;
  }

  return (
    <div className="mx-auto max-w-2xl space-y-6">
      <div>
        <h1 className="text-2xl font-semibold">Workspace settings</h1>
        <p className="mt-1 text-sm text-muted-foreground">
          Update workspace details visible to your team.
        </p>
      </div>
      <Card>
        <CardHeader>
          <CardTitle className="text-base">General</CardTitle>
          <CardDescription>Slug: {workspace?.slug}</CardDescription>
        </CardHeader>
        <CardContent>
          <form className="space-y-4" onSubmit={(event) => void save(event)}>
            <div className="space-y-2">
              <Label htmlFor="name">Name</Label>
              <Input
                id="name"
                value={name}
                onChange={(event) => setName(event.target.value)}
              />
            </div>
            <div className="space-y-2">
              <Label htmlFor="description">Description</Label>
              <Input
                id="description"
                value={description}
                onChange={(event) => setDescription(event.target.value)}
              />
            </div>
            {error ? (
              <ErrorState title="Save failed" description={error} />
            ) : null}
            {message ? (
              <p className="text-sm text-primary" role="status">
                {message}
              </p>
            ) : null}
            <Button type="submit" disabled={saving}>
              {saving ? "Saving…" : "Save changes"}
            </Button>
          </form>
        </CardContent>
      </Card>
      <Card className="border-destructive/40">
        <CardHeader>
          <CardTitle className="text-base text-destructive">
            Danger zone
          </CardTitle>
          <CardDescription>
            Only workspace owners can delete a workspace.
          </CardDescription>
        </CardHeader>
        <CardContent>
          <Button variant="outline" onClick={() => void deleteWorkspace()}>
            Delete workspace
          </Button>
        </CardContent>
      </Card>
    </div>
  );
}
