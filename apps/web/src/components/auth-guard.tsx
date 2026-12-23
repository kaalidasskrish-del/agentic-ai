import { Navigate, Outlet } from "react-router-dom";

import { LoadingState } from "@/components/feedback-states";
import { useAuth } from "@/context/auth-context";

export function AuthGuard() {
  const { user, loading } = useAuth();
  if (loading) {
    return <LoadingState title="Checking your session" />;
  }
  if (!user) {
    return <Navigate to="/login" replace />;
  }
  return <Outlet />;
}
