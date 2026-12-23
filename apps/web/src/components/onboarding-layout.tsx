import { Outlet } from "react-router-dom";

import { AppShell } from "@/components/app-shell";
import { LoadingState } from "@/components/feedback-states";
import { useAuth } from "@/context/auth-context";

export function OnboardingLayout() {
  const { user, loading, logout } = useAuth();
  if (loading || !user) {
    return <LoadingState title="Loading" />;
  }
  return (
    <AppShell
      user={user}
      workspaces={[]}
      currentWorkspace={null}
      onLogout={() => void logout()}
    >
      <Outlet />
    </AppShell>
  );
}
