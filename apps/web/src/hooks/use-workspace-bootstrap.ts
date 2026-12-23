import { useEffect, useState } from "react";

import { ApiError, workspaceApi, type Workspace } from "@/lib/api";

export function useWorkspaceBootstrap(workspaceId?: string) {
  const [workspaces, setWorkspaces] = useState<Workspace[]>([]);
  const [currentWorkspace, setCurrentWorkspace] = useState<Workspace | null>(
    null,
  );
  const [loading, setLoading] = useState(true);
  const [redirectTo, setRedirectTo] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    void (async () => {
      try {
        const list = await workspaceApi.list();
        if (cancelled) return;
        setWorkspaces(list);
        if (list.length === 0) {
          setRedirectTo("/workspaces/new");
          return;
        }
        const stored = localStorage.getItem("stp_active_workspace_id");
        const targetId =
          workspaceId ?? stored ?? (list.length === 1 ? list[0].id : null);
        if (!targetId) {
          setRedirectTo("/workspaces/select");
          return;
        }
        const workspace = list.find((item) => item.id === targetId) ?? list[0];
        localStorage.setItem("stp_active_workspace_id", workspace.id);
        setCurrentWorkspace(workspace);
        if (workspaceId && workspace.id !== workspaceId) {
          setRedirectTo(`/w/${workspace.id}/projects`);
        }
      } catch (error) {
        if (error instanceof ApiError && error.status === 401) {
          setRedirectTo("/login");
        } else {
          throw error;
        }
      } finally {
        if (!cancelled) setLoading(false);
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [workspaceId]);

  return { workspaces, currentWorkspace, loading, redirectTo };
}
