"use client";

import { useEffect, useState, type FormEvent } from "react";
import { Button } from "../../components/ui";

type Settings = { consent_text: string; version: number; enabled: boolean; assigned_user_id: string | null };

export function FirmWebsiteIntake({ firmId }: { firmId: string }) {
  const base = "/api/firm-workspaces/" + encodeURIComponent(firmId) + "/website-intake";
  const [settings, setSettings] = useState<Settings | null>(null);
  const [visible, setVisible] = useState(false);
  const [members, setMembers] = useState<{ id: string; name: string }[]>([]);
  const [assignee, setAssignee] = useState("");
  const [consent, setConsent] = useState("");
  const [token, setToken] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    const controller = new AbortController();
    void fetch(base, { signal: controller.signal, cache: "no-store" }).then(async response => {
      if (response.status === 403) return;
      if (!response.ok) throw new Error();
      const data: Settings | null = await response.json();
      const roster = await fetch(base.replace(/\/website-intake$/, "/matter-assignees"), { signal: controller.signal, cache: "no-store" });
      if (!roster.ok) throw new Error();
      const rows: { id: string; name: string }[] = await roster.json();
      if (controller.signal.aborted) return;
      setSettings(data);
      setMembers(rows);
      setAssignee(rows.some(row => row.id === data?.assigned_user_id) ? data?.assigned_user_id ?? "" : "");
      setConsent(data?.consent_text ?? "");
      setVisible(true);
    }).catch(() => {
      if (!controller.signal.aborted) setError("Could not load website intake settings.");
    });
    return () => controller.abort();
  }, [base]);

  async function save(disable: boolean) {
    setBusy(true);
    setError("");
    setToken("");
    try {
      const response = await fetch(base + (disable ? "/disable" : "/rotate"), disable ? { method: "PATCH" } : {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ consent_text: consent, expected_version: settings?.version ?? 0, assigned_user_id: assignee || null }),
      });
      const data = await response.json();
      if (!response.ok) throw new Error(typeof data.detail === "string" ? data.detail : "Could not save website intake settings.");
      setSettings({ enabled: data.enabled, version: data.version, consent_text: data.consent_text, assigned_user_id: data.assigned_user_id });
      setToken(data.token ?? "");
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Could not save website intake settings.");
    } finally {
      setBusy(false);
    }
  }

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    void save(false);
  }

  if (!visible) return error ? <p role="alert">{error}</p> : null;
  return <section className="space-y-3 rounded-lg border border-slate-200 bg-white p-5">
    <h2 className="text-lg font-semibold">Website intake</h2>
    <p role="status">{settings?.enabled ? "Enabled, consent version " + settings.version : "Disabled"}</p>
    <form className="space-y-3" onSubmit={submit}>
      <label className="field">Consent text<textarea value={consent} onChange={event => setConsent(event.target.value)} maxLength={2000} required /></label>
      <label className="field">Default assignee<select value={assignee} onChange={event => setAssignee(event.target.value)}>
        <option value="">Unassigned staff queue</option>
        {members.map(member => <option key={member.id} value={member.id}>{member.name}</option>)}
      </select></label>
      <Button type="submit" disabled={busy}>{settings ? "Save and rotate token" : "Enable intake and create token"}</Button>
      {settings?.enabled && <Button type="button" disabled={busy} onClick={() => void save(true)}>Disable intake</Button>}
    </form>
    {token && <label className="field">Server token, shown once<input value={token} readOnly autoComplete="off" onFocus={event => event.currentTarget.select()} /></label>}
    {token && <p>Keep this token in your website server configuration. Rotating it immediately expires the previous token.</p>}
    {error && <p role="alert">{error}</p>}
  </section>;
}
