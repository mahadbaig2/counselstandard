"use client";

import { useEffect, useState } from "react";
import { useStaff } from "@/app/components/staff-gate";
import { request } from "@/app/lib/crm";

export default function AccountPage() {
  const { user } = useStaff();

  const [name, setName] = useState(
    (user?.name || "").replace(/\s*\(Legacy Alias\)/i, "")
  );
  const [timezone, setTimezone] = useState("UTC");
  const [saving, setSaving] = useState(false);
  const [feedback, setFeedback] = useState<string | null>(null);

  useEffect(() => {
    async function loadProfile() {
      try {
        const data = await request<{ name?: string; timezone?: string }>("/profile");
        if (data.name) setName(String(data.name).replace(/\s*\(Legacy Alias\)/i, ""));
        if (data.timezone) setTimezone(data.timezone);
      } catch (err: unknown) {
        console.error("Failed to load profile:", err);
      }
    }
    void loadProfile();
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
      setFeedback("Profile preferences saved.");
    } catch (err: unknown) {
      setFeedback(`Save failed: ${err instanceof Error ? err.message : "Request error"}`);
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="max-w-3xl mx-auto p-6 space-y-6">
      <div>
        <h1 className="text-xl font-semibold text-[#172334]">Personal Account</h1>
        <p className="text-xs text-[#526174] mt-1">
          Manage your display name, calendar timezone for consultation bookings, and active session details.
        </p>
      </div>

      {feedback && (
        <div className="p-3 bg-emerald-50 border border-emerald-200 text-emerald-800 rounded text-xs">
          {feedback}
        </div>
      )}

      <div className="bg-white rounded border border-[#DCE2EA] shadow-2xs p-6">
        <form onSubmit={handleSave} className="space-y-5 text-xs">
          <div>
            <label className="block font-medium text-[#172334] mb-1">Full name</label>
            <input
              type="text"
              required
              value={name}
              onChange={(e) => setName(e.target.value)}
              className="w-full px-3 py-2 rounded border border-[#CBD5E1] bg-white focus:outline-none focus:ring-1 focus:ring-[#1648D8]"
            />
          </div>

          <div>
            <label className="block font-medium text-[#172334] mb-1">Email address</label>
            <input
              type="text"
              disabled
              value={user?.email || "eleanor.vance@example.invalid"}
              className="w-full px-3 py-2 rounded border border-[#DCE2EA] bg-[#F8FAFC] text-[#526174] font-mono"
            />
            <span className="text-[11px] text-[#526174] mt-1 block">
              Firm email addresses are managed in Team & Access.
            </span>
          </div>

          <div>
            <label className="block font-medium text-[#172334] mb-1">
              Timezone (used for consultation calendars and follow-up deadlines)
            </label>
            <select
              value={timezone}
              onChange={(e) => setTimezone(e.target.value)}
              className="w-full px-3 py-2 rounded border border-[#CBD5E1] bg-white focus:outline-none focus:ring-1 focus:ring-[#1648D8]"
            >
              <option value="Europe/London">Europe/London (GMT / BST)</option>
              <option value="Europe/Dublin">Europe/Dublin (GMT / IST)</option>
              <option value="America/New_York">America/New_York (EST / EDT)</option>
              <option value="Asia/Karachi">Asia/Karachi (PKT)</option>
              <option value="Asia/Dubai">Asia/Dubai (GST)</option>
              <option value="UTC">UTC (Coordinated Universal Time)</option>
            </select>
          </div>

          <div className="pt-4 border-t border-[#DCE2EA] flex justify-end">
            <button
              type="submit"
              disabled={saving}
              className="px-4 py-2 rounded bg-[#1648D8] hover:bg-[#1039B2] text-white font-medium disabled:opacity-50 transition-colors"
            >
              {saving ? "Saving…" : "Save preferences"}
            </button>
          </div>
        </form>
      </div>

      {/* Session details */}
      <div className="bg-white rounded border border-[#DCE2EA] shadow-2xs p-6 space-y-3">
        <h2 className="text-sm font-semibold text-[#172334]">Active session</h2>
        <div className="text-xs text-[#526174] space-y-1.5">
          <p>Signed in as: <strong className="text-[#172334]">{name || user?.name}</strong> ({user?.role_name || "Management"})</p>
          <p>Firm membership: <strong className="text-[#172334]">See workspace settings</strong></p>
          <p>Session status: <span className="font-semibold text-emerald-700">Authenticated</span></p>
        </div>
      </div>
    </div>
  );
}
