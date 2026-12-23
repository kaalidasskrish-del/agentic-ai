import { Navigate, Outlet, useParams } from "react-router-dom";

import { AppShell } from "@/components/app-shell";
import { LoadingState } from "@/components/feedback-states";
import { useAuth } from "@/context/auth-context";
import { useWorkspaceBootstrap } from "@/hooks/use-workspace-bootstrap";

export function ProtectedLayout() {
  const { user, loading, logout } = useAuth();
  const { workspaceId } = useParams();
  const bootstrap = useWorkspaceBootstrap(workspaceId);

  if (loading || bootstrap.loading) {
    return <LoadingState title="Loading your workspace" />;
  }

  if (!user) {
    return <Navigate to="/login" replace />;
  }

  if (bootstrap.redirectTo) {
    return <Navigate to={bootstrap.redirectTo} replace />;
  }

  return (
    <AppShell
      user={user}
      workspaces={bootstrap.workspaces}
      currentWorkspace={bootstrap.currentWorkspace}
      onLogout={() => void logout()}
    >
      <Outlet />
    </AppShell>
  );
}
