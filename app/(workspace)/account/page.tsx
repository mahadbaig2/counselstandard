"use client";

import { useEffect, useState } from "react";
import { useStaff } from "@/app/components/staff-gate";
import { request } from "@/app/lib/crm";

export default function AccountPage() {
  const { user } = useStaff();

  const [name, setName] = useState(user?.name || "");
  const [timezone, setTimezone] = useState("Europe/London");
  const [saving, setSaving] = useState(false);
  const [feedback, setFeedback] = useState<string | null>(null);

  useEffect(() => {
    async function loadProfile() {
      try {
        const data = await request<any>("/profile");
        if (data.name) setName(data.name);
        if (data.timezone) setTimezone(data.timezone);
      } catch (err: any) {
        console.error("Failed to load profile:", err);
      }
    }
    loadProfile();
  }, []);

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    setFeedback(null);
    try {
      await request("/profile", {
        method: "PATCH",
        body: JSON.stringify({
          name: name.trim(),
          timezone: timezone,
        }),
      });
      setFeedback("Profile preferences saved successfully.");
    } catch (err: any) {
      setFeedback(`Save failed: ${err.message}`);
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="max-w-3xl mx-auto p-6 space-y-6">
      <div>
        <h1 className="text-xl font-semibold text-slate-900">Personal Account & Preferences</h1>
        <p className="text-xs text-slate-500 mt-1">
          Manage your display name, system timezone for meeting confirmations, and session controls.
        </p>
      </div>

      {feedback && (
        <div className="p-3 bg-emerald-50 border border-emerald-200 text-emerald-800 rounded text-xs">
          {feedback}
        </div>
      )}

      <div className="bg-white rounded border shadow-sm p-6" style={{ borderColor: "var(--color-border)" }}>
        <form onSubmit={handleSave} className="space-y-6 text-xs">
          <div>
            <label className="block font-medium text-slate-700 mb-1">Full Name</label>
            <input
              type="text"
              required
              value={name}
              onChange={(e) => setName(e.target.value)}
              className="w-full px-3 py-2 rounded border bg-slate-50 focus:bg-white focus:outline-none focus:ring-1 focus:ring-blue-600"
              style={{ borderColor: "var(--color-border)" }}
            />
          </div>

          <div>
            <label className="block font-medium text-slate-700 mb-1">Email Address</label>
            <input
              type="text"
              disabled
              value={user?.email || "staff@alderlegal.example"}
              className="w-full px-3 py-2 rounded border bg-slate-100 text-slate-500 font-mono"
              style={{ borderColor: "var(--color-border)" }}
            />
            <span className="text-[11px] text-slate-400 mt-1 block">
              Email addresses are managed centrally by the management team.
            </span>
          </div>

          <div>
            <label className="block font-medium text-slate-700 mb-1">
              Operational Timezone (affects all meeting calendars and due date calculations)
            </label>
            <select
              value={timezone}
              onChange={(e) => setTimezone(e.target.value)}
              className="w-full px-3 py-2 rounded border bg-slate-50 focus:bg-white focus:outline-none focus:ring-1 focus:ring-blue-600 font-sans"
              style={{ borderColor: "var(--color-border)" }}
            >
              <option value="Europe/London">Europe/London (GMT / BST)</option>
              <option value="Asia/Karachi">Asia/Karachi (PKT, UTC+5)</option>
              <option value="America/New_York">America/New_York (EST / EDT)</option>
              <option value="UTC">UTC (Coordinated Universal Time)</option>
            </select>
          </div>

          <div className="pt-4 border-t flex justify-end" style={{ borderColor: "var(--color-border)" }}>
            <button
              type="submit"
              disabled={saving}
              className="px-4 py-2 rounded bg-blue-600 hover:bg-blue-700 text-white font-medium disabled:opacity-50 transition-colors"
            >
              {saving ? "Saving Preferences..." : "Save Preferences"}
            </button>
          </div>
        </form>
      </div>

      {/* Session details */}
      <div className="bg-white rounded border shadow-sm p-6 space-y-3" style={{ borderColor: "var(--color-border)" }}>
        <h2 className="text-sm font-semibold text-slate-900">Active Authentication Session</h2>
        <div className="text-xs text-slate-600 space-y-1">
          <p>Logged in as: <strong>{user?.name}</strong> ({user?.role_name || "Staff"})</p>
          <p>Session mode: <span className="font-mono text-emerald-700">Isolated Presentation Sandbox</span></p>
          <p>Session expires: <strong>In 12 hours</strong></p>
        </div>
      </div>
    </div>
  );
}
