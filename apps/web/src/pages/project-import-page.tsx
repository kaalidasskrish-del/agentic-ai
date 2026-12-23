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
import { ApiError, importApi } from "@/lib/api";

export function ProjectImportPage() {
  const { workspaceId = "", projectId = "" } = useParams();
  const navigate = useNavigate();
  const [githubRepo, setGithubRepo] = useState("");
  const [branch, setBranch] = useState("main");
  const [token, setToken] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function onZipSelected(file: File | null) {
    if (!file) return;
    setBusy(true);
    setError(null);
    try {
      const row = await importApi.uploadZip(workspaceId, projectId, file);
      void navigate(
        `/w/${workspaceId}/projects/${projectId}/imports/${row.id}/progress`,
      );
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Upload failed.");
    } finally {
      setBusy(false);
    }
  }

  async function connectGitHub(event: React.FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError(null);
    try {
      await importApi.connectGitHub(token);
      setToken("");
    } catch (err) {
      setError(
        err instanceof ApiError ? err.message : "GitHub connection failed.",
      );
    } finally {
      setBusy(false);
    }
  }

  async function startGithubImport(event: React.FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError(null);
    try {
      const row = await importApi.startGithubImport(workspaceId, projectId, {
        repository: githubRepo,
        branch,
      });
      void navigate(
        `/w/${workspaceId}/projects/${projectId}/imports/${row.id}/progress`,
      );
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "GitHub import failed.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="mx-auto max-w-3xl space-y-6">
      <div>
        <p className="text-sm text-muted-foreground">
          <Link
            className="hover:text-primary"
            to={`/w/${workspaceId}/projects/${projectId}`}
          >
            Project
          </Link>
        </p>
        <h1 className="text-2xl font-semibold">Import repository</h1>
        <p className="mt-1 text-sm text-muted-foreground">
          Upload a ZIP archive or import from GitHub. Source code is analyzed
          statically and never executed on the platform.
        </p>
      </div>
      {error ? <ErrorState title="Import error" description={error} /> : null}
      <Card>
        <CardHeader>
          <CardTitle className="text-base">ZIP upload</CardTitle>
          <CardDescription>
            Maximum size is enforced by your administrator.
          </CardDescription>
        </CardHeader>
        <CardContent>
          <Input
            type="file"
            accept=".zip,application/zip"
            disabled={busy}
            onChange={(event) =>
              void onZipSelected(event.target.files?.[0] ?? null)
            }
          />
        </CardContent>
      </Card>
      <Card>
        <CardHeader>
          <CardTitle className="text-base">GitHub connection</CardTitle>
          <CardDescription>
            Use a personal access token with repository read scope. Passwords
            are never stored.
          </CardDescription>
        </CardHeader>
        <CardContent>
          <form
            className="space-y-3"
            onSubmit={(event) => void connectGitHub(event)}
          >
            <Label htmlFor="githubToken">Access token</Label>
            <Input
              id="githubToken"
              type="password"
              autoComplete="off"
              value={token}
              onChange={(event) => setToken(event.target.value)}
            />
            <Button type="submit" disabled={busy || !token}>
              Connect GitHub
            </Button>
          </form>
        </CardContent>
      </Card>
      <Card>
        <CardHeader>
          <CardTitle className="text-base">Import from GitHub</CardTitle>
        </CardHeader>
        <CardContent>
          <form
            className="space-y-3"
            onSubmit={(event) => void startGithubImport(event)}
          >
            <div className="space-y-2">
              <Label htmlFor="repo">Repository (owner/name)</Label>
              <Input
                id="repo"
                placeholder="acme/checkout-service"
                value={githubRepo}
                onChange={(event) => setGithubRepo(event.target.value)}
              />
            </div>
            <div className="space-y-2">
              <Label htmlFor="branch">Branch</Label>
              <Input
                id="branch"
                value={branch}
                onChange={(event) => setBranch(event.target.value)}
              />
            </div>
            <Button type="submit" disabled={busy || !githubRepo}>
              Start GitHub import
            </Button>
          </form>
        </CardContent>
      </Card>
    </div>
  );
}
