"use client";

import { useCallback, useEffect, useState, type FormEvent } from "react";
import { Button } from "../../components/ui";

type Team = {
  members: { id: string; name: string; role: string; permissions?: string[] }[];
  invitations: { id: string; email: string; role: string; expires_at: string; accepted: boolean; revoked: boolean; expired: boolean }[];
};

export function FirmTeam({ firmId }: { firmId: string }) {
  const base = `/api/firm-workspaces/${encodeURIComponent(firmId)}`;
  const [team, setTeam] = useState<Team | null>(null);
  const [link, setLink] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  const load = useCallback(async (signal?: AbortSignal) => {
    const response = await fetch(base + "/team", { cache: "no-store", signal });
    if (response.status === 403) return;
    if (!response.ok) throw new Error("Could not load team access.");
    const data = await response.json();
    if (!signal?.aborted) setTeam(data);
  }, [base]);

  useEffect(() => {
    const controller = new AbortController();
    void load(controller.signal).catch(() => {
      if (!controller.signal.aborted) setError("Could not load team access.");
    });
    return () => controller.abort();
  }, [load]);

  async function change(path: string, init: RequestInit) {
    setError("");
    setLink("");
    setBusy(true);
    try {
      const response = await fetch(base + path, init);
      const data = await response.json().catch(() => null);
      if (!response.ok) throw new Error(typeof data?.detail === "string" ? data.detail : "Could not update team access.");
      if (data?.token) {
        setLink(window.location.origin + "/workspaces/accept-invitation#" + data.token);
      }
      await load();
      return true;
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Could not update team access.");
      return false;
    } finally {
      setBusy(false);
    }
  }

  async function invite(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = event.currentTarget;
    const fields = Object.fromEntries(new FormData(form));
    if (await change("/invitations", {
      method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(fields),
    })) form.reset();
  }

  if (!team) return error ? <p role="alert">{error}</p> : null;

  return <section className="space-y-4 rounded-lg border border-slate-200 bg-white p-5">
    <h2 className="text-lg font-semibold">Team access</h2>
    {error && <p role="alert">{error}</p>}
    <ul className="divide-y">{team.members.map(member => <li key={member.id} className="flex flex-wrap items-center justify-between gap-3 py-2">
      <div>
        <span>{member.name} · {member.role.replace("role-workspace-", "")}</span>
        {member.permissions && member.permissions.length > 0 && (
          <p className="text-xs text-slate-600">Permissions: {member.permissions.join(", ")}</p>
        )}
      </div>
      {member.role !== "role-workspace-owner" && <Button disabled={busy} onClick={() => {
        if (window.confirm(`Revoke ${member.name}'s access to this firm?`)) {
          void change(`/team/${encodeURIComponent(member.id)}/revoke`, { method: "PATCH" });
        }
      }}>Revoke access</Button>}
    </li>)}</ul>
    <form onSubmit={invite} className="flex flex-wrap items-end gap-3">
      <div className="field"><label htmlFor="invite-email">Invite email</label>
        <input id="invite-email" name="email" type="email" maxLength={255} required />
      </div>
      <div className="field"><label htmlFor="invite-role">Role</label>
        <select id="invite-role" name="role">
          <option value="staff">Intake staff</option>
          <option value="lawyer">Lawyer</option>
          <option value="reviewer">Reviewer</option>
          <option value="admin">Firm administrator</option>
          <option value="viewer">Viewer</option>
        </select>
      </div>
      <Button type="submit" disabled={busy}>Generate invite link</Button>
    </form>
    {link && <div className="field">
      <label htmlFor="invite-link">Copy and share this link with the invitee</label>
      <input id="invite-link" readOnly value={link} onFocus={event => event.currentTarget.select()} />
      <p role="status">The link expires in two days and only works for the invited email address.</p>
    </div>}
    {team.invitations.length > 0 && <ul className="divide-y" aria-label="Invitations">
      {team.invitations.map(invitation => {
        const expired = invitation.expired;
        const state = invitation.accepted ? "Accepted" : invitation.revoked ? "Revoked" : expired ? "Expired" : "Pending";
        return <li key={invitation.id} className="flex flex-wrap items-center justify-between gap-3 py-2">
          <span>{invitation.email} · {state}</span>
          {state === "Pending" && <Button disabled={busy} onClick={() => void change(`/invitations/${invitation.id}/revoke`, { method: "PATCH" })}>Revoke invitation</Button>}
        </li>;
      })}
    </ul>}
  </section>;
}
