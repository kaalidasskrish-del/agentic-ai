import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";

import { AuthGuard } from "@/components/auth-guard";
import { OnboardingLayout } from "@/components/onboarding-layout";
import { ProtectedLayout } from "@/components/protected-layout";
import { AuthProvider } from "@/context/auth-context";
import { LoginPage } from "@/pages/login-page";
import { MembersPage } from "@/pages/members-page";
import { ProjectCreatePage } from "@/pages/project-create-page";
import { ImportProgressPage } from "@/pages/import-progress-page";
import { ProjectDetailPage } from "@/pages/project-detail-page";
import { ProjectDiscoveryPage } from "@/pages/project-discovery-page";
import { ProjectImportHistoryPage } from "@/pages/project-import-history-page";
import { ProjectImportPage } from "@/pages/project-import-page";
import { ProjectRequirementsPage } from "@/pages/project-requirements-page";
import { ProjectAutomationPage } from "@/pages/project-automation-page";
import { ProjectExecutionsPage } from "@/pages/project-executions-page";
import { ProjectFailureAnalysisPage } from "@/pages/project-failure-analysis-page";
import { ProjectQualityPage } from "@/pages/project-quality-page";
import { ProjectTestsPage } from "@/pages/project-tests-page";
import { ProjectsPage } from "@/pages/projects-page";
import { RegisterPage } from "@/pages/register-page";
import { WorkspaceCreatePage } from "@/pages/workspace-create-page";
import { WorkspaceSelectPage } from "@/pages/workspace-select-page";
import { WorkspaceSettingsPage } from "@/pages/workspace-settings-page";

function HomeRedirect() {
  const stored = localStorage.getItem("stp_active_workspace_id");
  if (stored) {
    return <Navigate to={`/w/${stored}/projects`} replace />;
  }
  return <Navigate to="/workspaces/select" replace />;
}

export default function App() {
  return (
    <AuthProvider>
      <BrowserRouter>
        <Routes>
          <Route path="/login" element={<LoginPage />} />
          <Route path="/register" element={<RegisterPage />} />
          <Route element={<AuthGuard />}>
            <Route path="/" element={<HomeRedirect />} />
            <Route element={<OnboardingLayout />}>
              <Route path="/workspaces/new" element={<WorkspaceCreatePage />} />
              <Route
                path="/workspaces/select"
                element={<WorkspaceSelectPage />}
              />
            </Route>
            <Route path="/w/:workspaceId" element={<ProtectedLayout />}>
              <Route path="projects" element={<ProjectsPage />} />
              <Route path="projects/new" element={<ProjectCreatePage />} />
              <Route
                path="projects/:projectId"
                element={<ProjectDetailPage />}
              />
              <Route
                path="projects/:projectId/import"
                element={<ProjectImportPage />}
              />
              <Route
                path="projects/:projectId/imports/:importId/progress"
                element={<ImportProgressPage />}
              />
              <Route
                path="projects/:projectId/discovery"
                element={<ProjectDiscoveryPage />}
              />
              <Route
                path="projects/:projectId/requirements"
                element={<ProjectRequirementsPage />}
              />
              <Route
                path="projects/:projectId/tests"
                element={<ProjectTestsPage />}
              />
              <Route
                path="projects/:projectId/automation"
                element={<ProjectAutomationPage />}
              />
              <Route
                path="projects/:projectId/executions"
                element={<ProjectExecutionsPage />}
              />
              <Route
                path="projects/:projectId/failure-analysis"
                element={<ProjectFailureAnalysisPage />}
              />
              <Route
                path="projects/:projectId/quality"
                element={<ProjectQualityPage />}
              />
              <Route
                path="projects/:projectId/history"
                element={<ProjectImportHistoryPage />}
              />
              <Route path="settings" element={<WorkspaceSettingsPage />} />
              <Route path="members" element={<MembersPage />} />
            </Route>
          </Route>
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </BrowserRouter>
    </AuthProvider>
  );
}
