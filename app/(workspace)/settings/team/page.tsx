"use client";

import { useEffect, useState } from "react";
import { useStaff } from "@/app/components/staff-gate";
import { request, dateTime, type StaffUser } from "@/app/lib/crm";
import { StatusBadge } from "@/app/components/ui/status-badge";
import { Icon } from "@/app/components/ui";

interface TeamMember {
  id: string;
  name: string;
  email: string;
  role: {
    id: string;
    name: string;
    permissions: string[];
  };
  is_active: boolean;
  version: number;
  created_at: string;
}

export default function TeamSettingsPage() {
  const { user } = useStaff();
  const [members, setMembers] = useState<TeamMember[]>([]);
  const [loading, setLoading] = useState(true);
  const [showInviteModal, setShowInviteModal] = useState(false);
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [roleId, setRoleId] = useState("role-intake");
  const [submitting, setSubmitting] = useState(false);
  const [feedback, setFeedback] = useState<string | null>(null);

  const fetchTeam = async () => {
    try {
      setLoading(true);
      const data = await request<TeamMember[]>("/admin/users");
      setMembers(data);
    } catch (err: any) {
      console.error("Failed to load team:", err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchTeam();
  }, []);

  const handleInvite = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!name.trim() || !email.trim()) return;
    setSubmitting(true);
    setFeedback(null);
    try {
      const idempotencyKey = `invite-${Date.now()}-${Math.random().toString(36).slice(2, 9)}`;
      await request("/admin/users", {
        method: "POST",
        headers: {
          "Idempotency-Key": idempotencyKey,
        },
        body: JSON.stringify({
          name: name.trim(),
          email: email.trim().toLowerCase(),
          role_id: roleId,
        }),
      });
      setShowInviteModal(false);
      setName("");
      setEmail("");
      setFeedback("Staff invitation created and onboarding link issued.");
      await fetchTeam();
    } catch (err: any) {
      setFeedback(`Invitation failed: ${err.message}`);
    } finally {
      setSubmitting(false);
    }
  };

  const toggleMemberActive = async (member: TeamMember) => {
    setFeedback(null);
    try {
      await request(`/admin/users/${member.id}`, {
        method: "PATCH",
        body: JSON.stringify({
          role_id: member.role.id,
          is_active: !member.is_active,
          expected_version: member.version,
        }),
      });
      setFeedback(`Updated access status for ${member.name}.`);
      await fetchTeam();
    } catch (err: any) {
      setFeedback(`Failed to update status: ${err.message}`);
    }
  };

  return (
    <div className="max-w-6xl mx-auto p-6 space-y-6">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-xl font-semibold text-slate-900">Staff & Access Permissions</h1>
          <p className="text-xs text-slate-500 mt-1">
            Manage authenticated solicitors, intake coordinators, and role-based permissions across Alder Legal.
          </p>
        </div>
        <button
          onClick={() => setShowInviteModal(true)}
          className="px-3.5 py-1.5 rounded bg-blue-600 hover:bg-blue-700 text-white text-xs font-medium transition-colors flex items-center gap-1.5"
        >
          <Icon name="plus" className="w-3.5 h-3.5" />
          Invite Staff Member
        </button>
      </div>

      {feedback && (
        <div className="p-3 bg-emerald-50 border border-emerald-200 text-emerald-800 rounded text-xs">
          {feedback}
        </div>
      )}

      {/* Team Table */}
      <div className="bg-white rounded border shadow-sm overflow-hidden" style={{ borderColor: "var(--color-border)" }}>
        <table className="w-full text-left text-xs">
          <thead>
            <tr className="bg-slate-50/70 border-b text-slate-500 font-medium" style={{ borderColor: "var(--color-border)" }}>
              <th className="py-2.5 px-6">Name & Title</th>
              <th className="py-2.5 px-4">Email</th>
              <th className="py-2.5 px-4">Role</th>
              <th className="py-2.5 px-4">Status</th>
              <th className="py-2.5 px-6 text-right">Access Control</th>
            </tr>
          </thead>
          <tbody className="divide-y" style={{ borderColor: "var(--color-border)" }}>
            {loading ? (
              <tr>
                <td colSpan={5} className="py-8 text-center text-slate-400 text-xs">
                  Loading team directory...
                </td>
              </tr>
            ) : (
              members.map((m) => (
                <tr key={m.id} className="hover:bg-slate-50">
                  <td className="py-3 px-6">
                    <div className="flex items-center gap-3">
                      <div className="w-8 h-8 rounded-full bg-blue-100 text-blue-700 font-semibold text-xs flex items-center justify-center">
                        {m.name.slice(0, 2).toUpperCase()}
                      </div>
                      <div>
                        <span className="font-semibold text-slate-900 block">{m.name}</span>
                        <span className="text-[11px] text-slate-400 font-mono">ID: {m.id}</span>
                      </div>
                    </div>
                  </td>
                  <td className="py-3 px-4 text-slate-600 font-mono text-[11px]">{m.email}</td>
                  <td className="py-3 px-4">
                    <span className="px-2 py-0.5 rounded bg-slate-100 text-slate-700 font-medium text-[11px]">
                      {m.role?.name || "Staff"}
                    </span>
                  </td>
                  <td className="py-3 px-4">
                    <StatusBadge
                      status={m.is_active ? "verified" : "failed"}
                      label={m.is_active ? "Active" : "Suspended"}
                    />
                  </td>
                  <td className="py-3 px-6 text-right">
                    <button
                      onClick={() => toggleMemberActive(m)}
                      className={`text-xs px-2.5 py-1 rounded border font-medium ${
                        m.is_active
                          ? "border-red-200 text-red-600 hover:bg-red-50"
                          : "border-slate-200 text-slate-700 hover:bg-slate-50"
                      }`}
                    >
                      {m.is_active ? "Suspend Access" : "Restore Access"}
                    </button>
                  </td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>

      {/* Role Capabilities Reference */}
      <div className="bg-white rounded border p-6 shadow-sm space-y-4" style={{ borderColor: "var(--color-border)" }}>
        <h2 className="text-sm font-semibold text-slate-900">Configured Role Permissions</h2>
        <div className="grid grid-cols-1 md:grid-cols-3 gap-4 text-xs">
          <div className="p-3 bg-slate-50 rounded border" style={{ borderColor: "var(--color-border)" }}>
            <p className="font-semibold text-slate-900 mb-1">Management Partner</p>
            <p className="text-slate-500 text-[11px]">
              Full access to view all enquiries, approve customer proposals, sign off knowledge, and manage team access.
            </p>
          </div>
          <div className="p-3 bg-slate-50 rounded border" style={{ borderColor: "var(--color-border)" }}>
            <p className="font-semibold text-slate-900 mb-1">Intake Coordinator</p>
            <p className="text-slate-500 text-[11px]">
              Supervise WhatsApp inbox, create manual enquiries, advance intake pipeline up to qualification, and take over threads.
            </p>
          </div>
          <div className="p-3 bg-slate-50 rounded border" style={{ borderColor: "var(--color-border)" }}>
            <p className="font-semibold text-slate-900 mb-1">Restricted Guest</p>
            <p className="text-slate-500 text-[11px]">
              Read-only visibility into assigned matters. Cannot modify stages or access team management.
            </p>
          </div>
        </div>
      </div>

      {/* Invite Modal */}
      {showInviteModal && (
        <div className="fixed inset-0 z-50 bg-black/40 flex items-center justify-center p-4">
          <div className="bg-white rounded-lg shadow-xl max-w-md w-full p-6 text-xs space-y-4">
            <div className="flex items-center justify-between border-b pb-3" style={{ borderColor: "var(--color-border)" }}>
              <h3 className="text-sm font-semibold text-slate-900">Invite New Staff Member</h3>
              <button
                onClick={() => setShowInviteModal(false)}
                className="text-slate-400 hover:text-slate-600 font-bold"
              >
                &times;
              </button>
            </div>

            <form onSubmit={handleInvite} className="space-y-4">
              <div>
                <label className="block font-medium text-slate-700 mb-1">Full Name</label>
                <input
                  type="text"
                  required
                  value={name}
                  onChange={(e) => setName(e.target.value)}
                  placeholder="e.g. David Sterling"
                  className="w-full px-3 py-2 rounded border bg-slate-50 focus:bg-white focus:outline-none focus:ring-1 focus:ring-blue-600"
                  style={{ borderColor: "var(--color-border)" }}
                />
              </div>

              <div>
                <label className="block font-medium text-slate-700 mb-1">Firm Email Address</label>
                <input
                  type="email"
                  required
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  placeholder="david.sterling@alderlegal.example"
                  className="w-full px-3 py-2 rounded border bg-slate-50 focus:bg-white focus:outline-none focus:ring-1 focus:ring-blue-600"
                  style={{ borderColor: "var(--color-border)" }}
                />
              </div>

              <div>
                <label className="block font-medium text-slate-700 mb-1">Assigned Role</label>
                <select
                  value={roleId}
                  onChange={(e) => setRoleId(e.target.value)}
                  className="w-full px-3 py-2 rounded border bg-slate-50 focus:bg-white focus:outline-none focus:ring-1 focus:ring-blue-600"
                  style={{ borderColor: "var(--color-border)" }}
                >
                  <option value="role-intake">Intake Coordinator</option>
                  <option value="role-management">Management Partner</option>
                  <option value="role-restricted-guest">Restricted Guest</option>
                </select>
              </div>

              <div className="flex items-center justify-end gap-2 pt-2">
                <button
                  type="button"
                  onClick={() => setShowInviteModal(false)}
                  className="px-3.5 py-1.5 rounded border text-slate-700 hover:bg-slate-50"
                  style={{ borderColor: "var(--color-border)" }}
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={submitting}
                  className="px-4 py-1.5 rounded bg-blue-600 hover:bg-blue-700 text-white font-medium disabled:opacity-50"
                >
                  {submitting ? "Sending..." : "Issue Invitation"}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
