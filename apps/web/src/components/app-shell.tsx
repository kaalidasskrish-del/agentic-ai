import { ChevronDown, LogOut, Menu, ShieldCheck, X } from "lucide-react";
import { type ReactNode, useState } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";

import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";
import type { User, Workspace } from "@/lib/api";

type AppShellProps = {
  children: ReactNode;
  user: User;
  workspaces: Workspace[];
  currentWorkspace: Workspace | null;
  onLogout: () => void;
};

export function AppShell({
  children,
  user,
  workspaces,
  currentWorkspace,
  onLogout,
}: AppShellProps) {
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [profileOpen, setProfileOpen] = useState(false);
  const location = useLocation();
  const navigate = useNavigate();

  const workspaceId = currentWorkspace?.id ?? "";
  const navigation = workspaceId
    ? [
        {
          label: "Projects",
          href: `/w/${workspaceId}/projects`,
        },
        {
          label: "Members",
          href: `/w/${workspaceId}/members`,
        },
        {
          label: "Settings",
          href: `/w/${workspaceId}/settings`,
        },
      ]
    : [];

  return (
    <div className="min-h-screen bg-background text-foreground">
      <a
        href="#main-content"
        className="sr-only z-50 rounded-md bg-background px-3 py-2 focus:not-sr-only focus:fixed focus:left-4 focus:top-4"
      >
        Skip to content
      </a>
      <aside
        className={cn(
          "fixed inset-y-0 left-0 z-40 w-64 border-r bg-sidebar transition-transform lg:translate-x-0",
          sidebarOpen ? "translate-x-0" : "-translate-x-full",
        )}
        aria-label="Primary navigation"
      >
        <div className="flex h-16 items-center gap-3 border-b px-5">
          <div className="grid size-8 place-items-center rounded-lg bg-primary text-primary-foreground">
            <ShieldCheck className="size-4" aria-hidden />
          </div>
          <div>
            <p className="text-sm font-semibold tracking-tight">
              SoftwareTestPilot
            </p>
            <p className="text-xs text-muted-foreground">Quality engineering</p>
          </div>
          <Button
            variant="ghost"
            size="icon"
            className="ml-auto lg:hidden"
            onClick={() => setSidebarOpen(false)}
            aria-label="Close navigation"
          >
            <X className="size-4" />
          </Button>
        </div>
        <nav className="space-y-4 p-3">
          <div>
            <p className="px-3 py-2 text-xs font-medium uppercase tracking-wider text-muted-foreground">
              Workspace
            </p>
            {currentWorkspace ? (
              <div className="px-3 pb-2">
                <p className="text-sm font-medium">{currentWorkspace.name}</p>
                <Link
                  className="text-xs text-primary hover:underline"
                  to="/workspaces/select"
                >
                  Switch workspace
                </Link>
              </div>
            ) : null}
            {navigation.map((item) => {
              const current = location.pathname.startsWith(item.href);
              return (
                <Link
                  key={item.href}
                  to={item.href}
                  aria-current={current ? "page" : undefined}
                  className={cn(
                    "flex h-9 items-center rounded-md px-3 text-sm font-medium",
                    current
                      ? "bg-sidebar-accent"
                      : "text-muted-foreground hover:bg-muted hover:text-foreground",
                  )}
                >
                  {item.label}
                </Link>
              );
            })}
          </div>
          {workspaces.length > 0 ? (
            <a className="sr-only" href="#workspace-switcher">
              Workspace switcher
            </a>
          ) : null}
        </nav>
      </aside>

      {sidebarOpen ? (
        <button
          className="fixed inset-0 z-30 bg-black/40 lg:hidden"
          onClick={() => setSidebarOpen(false)}
          aria-label="Close navigation overlay"
        />
      ) : null}

      <div className="lg:pl-64">
        <header className="sticky top-0 z-20 flex h-16 items-center border-b bg-background/90 px-4 backdrop-blur md:px-6">
          <Button
            variant="ghost"
            size="icon"
            className="mr-3 lg:hidden"
            onClick={() => setSidebarOpen(true)}
            aria-label="Open navigation"
          >
            <Menu className="size-5" />
          </Button>
          <div>
            <p className="text-sm font-medium">
              {currentWorkspace?.name ?? "Workspace"}
            </p>
            <p className="text-xs text-muted-foreground">
              {currentWorkspace ? "Project management" : "Getting started"}
            </p>
          </div>
          <div className="relative ml-auto">
            <Button
              variant="outline"
              className="gap-2"
              onClick={() => setProfileOpen((open) => !open)}
              aria-expanded={profileOpen}
              aria-haspopup="menu"
            >
              {user.display_name}
              <ChevronDown className="size-4" />
            </Button>
            {profileOpen ? (
              <div
                className="absolute right-0 mt-2 w-56 rounded-md border bg-background p-2 shadow-md"
                role="menu"
              >
                <p className="px-2 py-1 text-sm font-medium">
                  {user.display_name}
                </p>
                <p className="px-2 pb-2 text-xs text-muted-foreground">
                  {user.email}
                </p>
                <Button
                  variant="ghost"
                  className="w-full justify-start"
                  onClick={() => {
                    setProfileOpen(false);
                    void navigate("/workspaces/new");
                  }}
                >
                  Create workspace
                </Button>
                <Button
                  variant="ghost"
                  className="w-full justify-start"
                  onClick={() => {
                    setProfileOpen(false);
                    onLogout();
                  }}
                >
                  <LogOut className="size-4" />
                  Sign out
                </Button>
              </div>
            ) : null}
          </div>
        </header>
        <main id="main-content" className="p-4 md:p-8">
          {children}
        </main>
      </div>
    </div>
  );
}
