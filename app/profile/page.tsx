"use client";

import Link from "next/link";
import { PushNotifications } from "../components/push-notifications";
import {
  useCallback,
  useEffect,
  useRef,
  useState,
  type FormEvent,
} from "react";
import { StaffGate, useStaff } from "../components/staff-gate";
import { Badge, Button } from "../components/ui";
import { signOut, type Profile } from "../lib/auth";
import { request } from "../lib/crm";

type Role = { id: string; name: string; permissions: string[] };
type Invitation = {
  user_id: string;
  delivery: string;
  activation_url: string | null;
  message?: string;
  password_reset?: boolean;
};
const permissionNames: Record<string, string> = {
  "users:manage": "Manage staff and roles",
  "enquiries:read": "View enquiries",
  "enquiries:write": "Create and update enquiries",
  "enquiries:assign": "Assign enquiry owners",
  "contacts:read": "View contacts",
  "contacts:write": "Update contacts",
  "metrics:read": "View management metrics",
  "proposals:approve": "Approve proposals",
};

function AccessRow({
  staff,
  roles,
  self,
  onSave,
  onInvite,
  busy,
}: {
  staff: Profile;
  roles: Role[];
  self: boolean;
  busy: boolean;
  onSave: (staff: Profile, role: string, active: boolean) => void;
  onInvite: (id: string, reset?: boolean) => void;
}) {
  const [role, setRole] = useState(staff.role_id);
  return (
    <article className="staff-row">
      <div>
        <strong>{staff.name}</strong>
        <p>{staff.email}</p>
        <Badge
          tone={
            !staff.is_active
              ? "neutral"
              : staff.last_error
                ? "error"
                : staff.onboarding_complete
                  ? "success"
                  : "warning"
          }
        >
          {!staff.is_active
            ? "Suspended"
            : staff.status === "legacy"
              ? "Test fixture"
              : staff.status === "pending"
                ? "Setup incomplete"
                : staff.onboarding_complete
                  ? "Active"
                  : "Awaiting onboarding"}
        </Badge>
        {staff.last_error && (
          <p role="status" className="auth-error">
            {staff.last_error}
          </p>
        )}
      </div>
      <div className="staff-controls">
        <label htmlFor={`role-${staff.id}`}>Role for {staff.name}</label>
        <select
          id={`role-${staff.id}`}
          value={role}
          onChange={(e) => setRole(e.target.value)}
          disabled={self || busy || staff.status === "legacy"}
        >
          {roles.map((r) => (
            <option key={r.id} value={r.id}>
              {r.name}
            </option>
          ))}
        </select>
        <div className="showcase-row">
          <Button
            disabled={
              self ||
              busy ||
              role === staff.role_id ||
              staff.status === "legacy"
            }
            onClick={() => onSave(staff, role, staff.is_active)}
          >
            Save role
          </Button>
          <Button
            disabled={self || busy || staff.status === "legacy"}
            onClick={() => onSave(staff, staff.role_id, !staff.is_active)}
          >
            {staff.is_active ? "Suspend access" : "Restore access"}
          </Button>
          {!staff.onboarding_complete && staff.is_active && (
            <Button disabled={busy} onClick={() => onInvite(staff.id)}>
              {staff.last_error ? "Retry setup" : "Resend invitation"}
            </Button>
          )}
          {staff.onboarding_complete &&
            staff.is_active &&
            staff.status !== "legacy" && (
              <Button disabled={busy} onClick={() => onInvite(staff.id, true)}>
                Send password reset
              </Button>
            )}
        </div>
        {self && <small>Your management access is protected.</small>}
      </div>
    </article>
  );
}

function ProfilePage() {
  const { profile } = useStaff();
  const [name, setName] = useState(profile.name);
  const [timezone, setTimezone] = useState(profile.timezone);
  const [staff, setStaff] = useState<Profile[]>([]);
  const [roles, setRoles] = useState<Role[]>([]);
  const [newName, setNewName] = useState("");
  const [email, setEmail] = useState("");
  const [roleId, setRoleId] = useState("");
  const [invitation, setInvitation] = useState<Invitation | null>(null);
  const [busy, setBusy] = useState(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");
  const key = useRef<string | null>(null);
  const canManage = profile.permissions.includes("users:manage");
  const loadStaff = useCallback(async () => {
    const [people, availableRoles] = await Promise.all([
      request<Profile[]>("/api/admin/users"),
      request<Role[]>("/api/admin/roles"),
    ]);
    setStaff(people);
    setRoles(availableRoles);
    setLoading(false);
  }, []);
  useEffect(() => {
    const timer = setTimeout(() => {
      if (canManage)
        void loadStaff().catch((e) => {
          setError(e.message);
          setLoading(false);
        });
    }, 0);
    return () => clearTimeout(timer);
  }, [canManage, loadStaff]);
  async function perform(action: () => Promise<void>) {
    setBusy(true);
    setError("");
    setMessage("");
    try {
      await action();
    } catch (e) {
      setError(
        e instanceof Error ? e.message : "The change could not be saved.",
      );
    } finally {
      setBusy(false);
    }
  }
  function saveProfile(event: FormEvent) {
    event.preventDefault();
    void perform(async () => {
      await request("/api/profile", undefined, {
        method: "PATCH",
        body: JSON.stringify({ name, timezone }),
      });
      setMessage("Your profile has been updated.");
    });
  }
  function addStaff(event: FormEvent) {
    event.preventDefault();
    void perform(async () => {
      key.current ??= crypto.randomUUID();
      const result = await request<Invitation>("/api/admin/users", undefined, {
        method: "POST",
        headers: { "Idempotency-Key": key.current },
        body: JSON.stringify({ name: newName, email, role_id: roleId }),
      });
      key.current = null;
      setInvitation(result);
      setNewName("");
      setEmail("");
      setRoleId("");
      await loadStaff();
    });
  }
  function saveAccess(person: Profile, role: string, active: boolean) {
    if (
      !active &&
      !window.confirm(
        `Suspend ${person.name}'s access to the CRM and AI connections?`,
      )
    )
      return;
    void perform(async () => {
      await request(`/api/admin/users/${person.id}`, undefined, {
        method: "PATCH",
        body: JSON.stringify({
          role_id: role,
          is_active: active,
          expected_version: person.version,
        }),
      });
      await loadStaff();
      setMessage(
        "Staff permissions updated. The change applies immediately across the CRM and AI connections.",
      );
    });
  }
  function invite(id: string, reset = false) {
    void perform(async () => {
      setInvitation({
        ...(await request<Invitation>(
          `/api/admin/users/${id}/${reset ? "password-reset" : "invite"}`,
          undefined,
          {
            method: "POST",
          },
        )),
        password_reset: reset,
      });
      await loadStaff();
    });
  }
  return (
    <main className="profile-shell">
      <header className="profile-heading">
        <div>
          <Link href="/" className="eyebrow">
            ← Back to workspace
          </Link>
          <h1>Profile & account</h1>
          <p>Your details, workspace access and team.</p>
        </div>
        <Button onClick={() => perform(signOut)} disabled={busy}>
          Sign out
        </Button>
      </header>
      {error && (
        <p role="alert" className="auth-error">
          {error}
        </p>
      )}
      {message && (
        <p role="status" className="success-notice">
          {message}
        </p>
      )}
      <PushNotifications />
      <div className="profile-grid">
        <section className="counsel-panel">
          <h2>Your profile</h2>
          <p>{profile.email}</p>
          <form onSubmit={saveProfile}>
            <div className="field">
              <label htmlFor="profile-name">Full name</label>
              <input
                id="profile-name"
                autoComplete="name"
                required
                minLength={2}
                maxLength={255}
                value={name}
                onChange={(e) => setName(e.target.value)}
              />
            </div>
            <div className="field">
              <label htmlFor="profile-timezone">Timezone</label>
              <select
                id="profile-timezone"
                value={timezone}
                onChange={(e) => setTimezone(e.target.value)}
              >
                {["Asia/Karachi", "Asia/Dubai", "Europe/London", "UTC"].map(
                  (z) => (
                    <option key={z}>{z}</option>
                  ),
                )}
              </select>
            </div>
            <Button variant="primary" type="submit" disabled={busy}>
              Save profile
            </Button>
          </form>
          <Link href="/onboarding">Change password</Link>
        </section>
        <section className="counsel-panel">
          <h2>Your access</h2>
          <Badge tone="success">{profile.role_name}</Badge>
          <ul className="permission-list">
            {profile.permissions.map((p) => (
              <li key={p}>{permissionNames[p] || p}</li>
            ))}
          </ul>
          <p>
            Your role applies to the workspace, Claude and ChatGPT. Each
            assistant still needs your explicit connection consent.
          </p>
          <Link href="/">Open workspace</Link>
        </section>
      </div>
      {canManage && (
        <section
          className="user-management"
          aria-labelledby="user-management-title"
        >
          <div className="section-heading">
            <h2 id="user-management-title">User management</h2>
            <p>Add staff and manage their access from one place.</p>
          </div>
          <section className="counsel-panel">
            <h3>Add a team member</h3>
            <p>
              We create their sign-in account, connect it to the CRM and apply
              the selected role automatically.
            </p>
            <form onSubmit={addStaff} className="add-staff-form">
              <div className="field">
                <label htmlFor="new-name">New user full name</label>
                <input
                  id="new-name"
                  required
                  minLength={2}
                  maxLength={255}
                  value={newName}
                  onChange={(e) => {
                    key.current = null;
                    setNewName(e.target.value);
                  }}
                />
              </div>
              <div className="field">
                <label htmlFor="new-email">New user email</label>
                <input
                  id="new-email"
                  type="email"
                  required
                  maxLength={255}
                  value={email}
                  onChange={(e) => {
                    key.current = null;
                    setEmail(e.target.value);
                  }}
                />
              </div>
              <div className="field">
                <label htmlFor="new-role">New user role</label>
                <select
                  id="new-role"
                  required
                  value={roleId}
                  onChange={(e) => {
                    key.current = null;
                    setRoleId(e.target.value);
                  }}
                >
                  <option value="">Choose a role</option>
                  {roles.map((r) => (
                    <option key={r.id} value={r.id}>
                      {r.name}
                    </option>
                  ))}
                </select>
              </div>
              {roleId && (
                <p className="role-summary">
                  {roles
                    .find((r) => r.id === roleId)
                    ?.permissions.map((p) => permissionNames[p] || p)
                    .join(" · ")}
                </p>
              )}
              <Button
                variant="primary"
                type="submit"
                disabled={busy || loading}
              >
                {busy ? "Saving…" : "Add user"}
              </Button>
            </form>
          </section>
          {invitation && (
            <section className="counsel-panel invitation-result" role="status">
              <h3>
                {invitation.delivery === "email_sent"
                  ? invitation.password_reset
                    ? "Password reset sent"
                    : "Invitation sent"
                  : invitation.delivery === "link_ready"
                    ? invitation.password_reset
                      ? "Share the password reset link"
                      : "Account ready — share the setup link"
                    : "Account setup needs attention"}
              </h3>
              <p>
                {invitation.delivery === "email_sent"
                  ? "The team member can open their email link and set a password."
                  : invitation.delivery === "link_ready"
                    ? "Email delivery is unavailable. Share this private, one-time activation link directly with the team member. Their account and role are already connected."
                    : invitation.message ||
                      "Use Retry setup on the staff record to complete the invitation."}
              </p>
              {invitation.activation_url && (
                <>
                  <label htmlFor="activation-link">
                    Private activation link
                  </label>
                  <input
                    id="activation-link"
                    readOnly
                    type="password"
                    value={invitation.activation_url}
                  />
                  <Button
                    onClick={() =>
                      navigator.clipboard
                        .writeText(invitation.activation_url!)
                        .then(() => setMessage("Activation link copied."))
                        .catch(() =>
                          setError(
                            "Unable to copy. Select the link field and copy it manually.",
                          ),
                        )
                    }
                  >
                    Copy activation link
                  </Button>
                </>
              )}
              <Button variant="quiet" onClick={() => setInvitation(null)}>
                Dismiss
              </Button>
            </section>
          )}
          <section className="counsel-panel">
            <div className="section-heading">
              <h3>Team members</h3>
              <Button disabled={busy} onClick={() => perform(loadStaff)}>
                Refresh team
              </Button>
            </div>
            {loading ? (
              <p role="status">Loading team…</p>
            ) : staff.length ? (
              staff.map((person) => (
                <AccessRow
                  key={`${person.id}-${person.version}`}
                  staff={person}
                  roles={roles}
                  self={person.id === profile.id}
                  onSave={saveAccess}
                  onInvite={invite}
                  busy={busy}
                />
              ))
            ) : (
              <p>No staff records to display.</p>
            )}
          </section>
        </section>
      )}
    </main>
  );
}

export default function Page() {
  return (
    <StaffGate>
      <ProfilePage />
    </StaffGate>
  );
}
