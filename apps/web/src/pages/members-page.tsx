import { useEffect, useState } from "react";
import { useParams } from "react-router-dom";

import { ErrorState, LoadingState } from "@/components/feedback-states";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import {
  ApiError,
  workspaceApi,
  type WorkspaceMember,
  type WorkspaceRole,
} from "@/lib/api";

const roles: WorkspaceRole[] = ["admin", "member", "viewer"];

export function MembersPage() {
  const { workspaceId = "" } = useParams();
  const [members, setMembers] = useState<WorkspaceMember[]>([]);
  const [email, setEmail] = useState("");
  const [inviteRole, setInviteRole] = useState<WorkspaceRole>("member");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [inviteToken, setInviteToken] = useState<string | null>(null);

  useEffect(() => {
    void workspaceApi
      .members(workspaceId)
      .then((items) => setMembers(items))
      .catch((err: unknown) => {
        setError(
          err instanceof ApiError ? err.message : "Unable to load members.",
        );
      })
      .finally(() => setLoading(false));
  }, [workspaceId]);

  async function invite(event: React.FormEvent) {
    event.preventDefault();
    setError(null);
    setInviteToken(null);
    try {
      const invitation = await workspaceApi.invite(workspaceId, {
        email,
        role: inviteRole,
      });
      setEmail("");
      if (invitation.accept_token) {
        setInviteToken(invitation.accept_token);
      }
      const items = await workspaceApi.members(workspaceId);
      setMembers(items);
    } catch (err) {
      setError(
        err instanceof ApiError ? err.message : "Unable to send invitation.",
      );
    }
  }

  async function removeMember(userId: string) {
    if (!window.confirm("Remove this member from the workspace?")) return;
    try {
      await workspaceApi.removeMember(workspaceId, userId);
      const items = await workspaceApi.members(workspaceId);
      setMembers(items);
    } catch (err) {
      setError(
        err instanceof ApiError ? err.message : "Unable to remove member.",
      );
    }
  }

  if (loading) {
    return <LoadingState title="Loading members" />;
  }

  return (
    <div className="mx-auto max-w-3xl space-y-6">
      <div>
        <h1 className="text-2xl font-semibold">Members</h1>
        <p className="mt-1 text-sm text-muted-foreground">
          Invite teammates and manage workspace roles.
        </p>
      </div>
      <Card>
        <CardHeader>
          <CardTitle className="text-base">Invite member</CardTitle>
        </CardHeader>
        <CardContent>
          <form
            className="grid gap-3 md:grid-cols-[1fr_auto_auto]"
            onSubmit={(event) => void invite(event)}
          >
            <div className="space-y-2">
              <Label htmlFor="inviteEmail">Email</Label>
              <Input
                id="inviteEmail"
                type="email"
                required
                value={email}
                onChange={(event) => setEmail(event.target.value)}
              />
            </div>
            <div className="space-y-2">
              <Label htmlFor="inviteRole">Role</Label>
              <select
                id="inviteRole"
                className="flex h-9 w-full rounded-md border border-border bg-background px-3 text-sm"
                value={inviteRole}
                onChange={(event) =>
                  setInviteRole(event.target.value as WorkspaceRole)
                }
              >
                {roles.map((role) => (
                  <option key={role} value={role}>
                    {role}
                  </option>
                ))}
              </select>
            </div>
            <p />
            <Button type="submit">Invite</Button>
          </form>
          {inviteToken ? (
            <p className="mt-3 text-xs text-muted-foreground" role="status">
              Development invitation token (email is not configured):{" "}
              <code>{inviteToken}</code>
            </p>
          ) : null}
        </CardContent>
      </Card>
      {error ? (
        <ErrorState title="Member action failed" description={error} />
      ) : null}
      <Card>
        <CardHeader>
          <CardTitle className="text-base">Current members</CardTitle>
        </CardHeader>
        <CardContent className="space-y-3">
          {members.map((member) => (
            <div
              key={member.id}
              className="flex flex-wrap items-center justify-between gap-2 rounded-md border p-3"
            >
              <div>
                <p className="font-medium">{member.user.display_name}</p>
                <p className="text-sm text-muted-foreground">
                  {member.user.email}
                </p>
              </div>
              <div className="flex items-center gap-2">
                <span className="text-sm capitalize">{member.role}</span>
                {member.role !== "owner" ? (
                  <Button
                    variant="outline"
                    size="sm"
                    onClick={() => void removeMember(member.user.id)}
                  >
                    Remove
                  </Button>
                ) : null}
              </div>
            </div>
          ))}
        </CardContent>
      </Card>
    </div>
  );
}
