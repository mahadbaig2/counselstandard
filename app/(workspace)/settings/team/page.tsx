"use client";

import { useEffect, useState } from "react";
import { request, initials } from "@/app/lib/crm";
import { StatusBadge } from "@/app/components/ui/status-badge";
import { Icon } from "@/app/components/ui";

interface TeamMember {
  id: string;
  name: string;
  email: string;
  role_id?: string;
  role_name?: string;
  role?: {
    id: string;
    name: string;
    permissions?: string[];
  };
  is_active: boolean;
  version: number;
  created_at?: string;
}

function formatRoleLabel(member: TeamMember): { label: string; scope: string; badgeClass: string } {
  const rawRole = member.role_name || member.role?.name || member.role_id || "";
  const lower = rawRole.toLowerCase();
  if (lower.includes("management")) {
    return {
      label: "Management Partner",
      scope: "Full workspace, approvals & team administration",
      badgeClass: "bg-[#EDF3FF] text-[#1648D8] border-[#1648D8]/20",
    };
  }
  if (lower.includes("intake")) {
    return {
      label: "Intake Coordinator",
      scope: "Enquiry intake, WhatsApp inbox & consultations",
      badgeClass: "bg-emerald-50 text-emerald-800 border-emerald-200",
    };
  }
  if (lower.includes("restricted") || lower.includes("associate")) {
    return {
      label: "Associate (Restricted)",
      scope: "Assigned enquiries & document review",
      badgeClass: "bg-slate-100 text-[#526174] border-[#DCE2EA]",
    };
  }
  return {
    label: rawRole || "Solicitor",
    scope: "Standard workspace access",
    badgeClass: "bg-slate-100 text-[#526174] border-[#DCE2EA]",
  };
}

export default function TeamSettingsPage() {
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
      // Filter out any legacy alias entries if present
      const clean = (data || []).filter((m) => !m.name.includes("Legacy Alias"));
      setMembers(clean);
    } catch (err: unknown) {
      console.error("Failed to load team:", err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void fetchTeam();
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
      setFeedback("Staff invitation created.");
      await fetchTeam();
    } catch (err: unknown) {
      setFeedback(`Invitation failed: ${err instanceof Error ? err.message : "Request error"}`);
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
          role_id: member.role_id || member.role?.id || "role-intake",
          is_active: !member.is_active,
          expected_version: member.version,
        }),
      });
      setFeedback(`Updated access status for ${member.name}.`);
      await fetchTeam();
    } catch (err: unknown) {
      setFeedback(`Failed to update status: ${err instanceof Error ? err.message : "Request error"}`);
    }
  };

  return (
    <div className="max-w-6xl mx-auto p-6 space-y-6">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-xl font-semibold text-[#172334]">Team & Access</h1>
          <p className="text-xs text-[#526174] mt-1">
            Manage solicitors, intake coordinators, and role permissions across Counsel Standard.
          </p>
        </div>
        <button
          onClick={() => setShowInviteModal(true)}
          className="px-3.5 py-1.5 rounded bg-[#1648D8] hover:bg-[#1039B2] text-white text-xs font-medium transition-colors flex items-center gap-1.5"
        >
          <Icon name="plus" className="w-3.5 h-3.5" />
          Invite staff member
        </button>
      </div>

      {feedback && (
        <div className="p-3 bg-emerald-50 border border-emerald-200 text-emerald-800 rounded text-xs">
          {feedback}
        </div>
      )}

      {/* Team Table */}
      <div className="bg-white rounded border border-[#DCE2EA] shadow-2xs overflow-hidden">
        <table className="w-full text-left text-xs">
          <thead>
            <tr className="bg-[#F8FAFC] border-b border-[#DCE2EA] text-[#526174] font-semibold">
              <th className="py-2.5 px-6">Team member</th>
              <th className="py-2.5 px-4">Email</th>
              <th className="py-2.5 px-4">Role</th>
              <th className="py-2.5 px-4">Permissions</th>
              <th className="py-2.5 px-4">Status</th>
              <th className="py-2.5 px-6 text-right">Actions</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-[#DCE2EA]">
            {loading ? (
              <tr>
                <td colSpan={6} className="py-8 text-center text-[#526174] text-xs">
                  Loading team directory…
                </td>
              </tr>
            ) : (
              members.map((m) => {
                const roleInfo = formatRoleLabel(m);
                const cleanName = m.name.replace(/\s*\(Legacy Alias\)/i, "");
                return (
                  <tr key={m.id} className="hover:bg-[#F8FAFC]">
                    <td className="py-3.5 px-6">
                      <div className="flex items-center gap-3">
                        <div className="w-8 h-8 rounded-full bg-[#EDF3FF] text-[#1648D8] font-bold text-xs flex items-center justify-center border border-[#1648D8]/20">
                          {initials(cleanName)}
                        </div>
                        <div>
                          <span className="font-semibold text-[#172334] block">{cleanName}</span>
                        </div>
                      </div>
                    </td>
                    <td className="py-3.5 px-4 text-[#526174] font-mono text-[11px]">{m.email}</td>
                    <td className="py-3.5 px-4">
                      <span className={`px-2 py-0.5 rounded border font-semibold text-[11px] ${roleInfo.badgeClass}`}>
                        {roleInfo.label}
                      </span>
                    </td>
                    <td className="py-3.5 px-4 text-[#526174] text-[11px]">{roleInfo.scope}</td>
                    <td className="py-3.5 px-4">
                      <StatusBadge
                        status={m.is_active ? "verified" : "failed"}
                        label={m.is_active ? "Active" : "Suspended"}
                      />
                    </td>
                    <td className="py-3.5 px-6 text-right">
                      <button
                        onClick={() => toggleMemberActive(m)}
                        className={`text-xs px-2.5 py-1 rounded border font-medium ${
                          m.is_active
                            ? "border-[#DCE2EA] text-[#526174] hover:text-red-600 hover:border-red-200 hover:bg-red-50"
                            : "border-[#DCE2EA] text-[#1648D8] hover:bg-[#EDF3FF]"
                        }`}
                      >
                        {m.is_active ? "Suspend" : "Restore"}
                      </button>
                    </td>
                  </tr>
                );
              })
            )}
          </tbody>
        </table>
      </div>

      {/* Role Capabilities Reference */}
      <div className="bg-white rounded border border-[#DCE2EA] p-6 shadow-2xs space-y-4">
        <h2 className="text-sm font-semibold text-[#172334]">Role permissions</h2>
        <div className="grid grid-cols-1 md:grid-cols-3 gap-4 text-xs">
          <div className="p-4 bg-[#F8FAFC] rounded border border-[#DCE2EA]">
            <p className="font-semibold text-[#172334] mb-1">Management Partner</p>
            <p className="text-[#526174] text-[11px] leading-relaxed">
              Full access to all enquiries, client message approvals, knowledge base sign-off, integrations, and team access.
            </p>
          </div>
          <div className="p-4 bg-[#F8FAFC] rounded border border-[#DCE2EA]">
            <p className="font-semibold text-[#172334] mb-1">Intake Coordinator</p>
            <p className="text-[#526174] text-[11px] leading-relaxed">
              Manage the WhatsApp inbox, create enquiries, log contact attempts, progress matters through qualification, and book consultations.
            </p>
          </div>
          <div className="p-4 bg-[#F8FAFC] rounded border border-[#DCE2EA]">
            <p className="font-semibold text-[#172334] mb-1">Associate (Restricted)</p>
            <p className="text-[#526174] text-[11px] leading-relaxed">
              Access assigned enquiries and review uploaded documents. Cannot alter workspace settings or manage staff accounts.
            </p>
          </div>
        </div>
      </div>

      {/* Invite Modal */}
      {showInviteModal && (
        <div className="fixed inset-0 z-50 bg-black/40 flex items-center justify-center p-4">
          <div className="bg-white rounded-lg shadow-xl max-w-md w-full p-6 text-xs space-y-4 border border-[#DCE2EA]">
            <div className="flex items-center justify-between border-b border-[#DCE2EA] pb-3">
              <h3 className="text-sm font-semibold text-[#172334]">Invite staff member</h3>
              <button
                onClick={() => setShowInviteModal(false)}
                className="text-[#526174] hover:text-[#172334] font-bold"
              >
                &times;
              </button>
            </div>

            <form onSubmit={handleInvite} className="space-y-4">
              <div>
                <label className="block font-medium text-[#172334] mb-1">Full name</label>
                <input
                  type="text"
                  required
                  value={name}
                  onChange={(e) => setName(e.target.value)}
                  placeholder="e.g. Alistair Sterling"
                  className="w-full px-3 py-2 rounded border border-[#CBD5E1] bg-white focus:outline-none focus:ring-1 focus:ring-[#1648D8]"
                />
              </div>

              <div>
                <label className="block font-medium text-[#172334] mb-1">Firm email address</label>
                <input
                  type="email"
                  required
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  placeholder="alistair.sterling@example.invalid"
                  className="w-full px-3 py-2 rounded border border-[#CBD5E1] bg-white focus:outline-none focus:ring-1 focus:ring-[#1648D8]"
                />
              </div>

              <div>
                <label className="block font-medium text-[#172334] mb-1">Role</label>
                <select
                  value={roleId}
                  onChange={(e) => setRoleId(e.target.value)}
                  className="w-full px-3 py-2 rounded border border-[#CBD5E1] bg-white focus:outline-none focus:ring-1 focus:ring-[#1648D8]"
                >
                  <option value="role-intake">Intake Coordinator</option>
                  <option value="role-management">Management Partner</option>
                  <option value="role-restricted-guest">Associate (Restricted)</option>
                </select>
              </div>

              <div className="flex items-center justify-end gap-2 pt-2">
                <button
                  type="button"
                  onClick={() => setShowInviteModal(false)}
                  className="px-3.5 py-1.5 rounded border border-[#DCE2EA] text-[#526174] hover:bg-[#F8FAFC]"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={submitting}
                  className="px-4 py-1.5 rounded bg-[#1648D8] hover:bg-[#1039B2] text-white font-medium disabled:opacity-50"
                >
                  {submitting ? "Sending…" : "Send invitation"}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
