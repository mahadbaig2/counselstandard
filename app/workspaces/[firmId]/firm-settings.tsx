"use client";

import { useCallback, useEffect, useState, type FormEvent } from "react";
import { FirmDataOps } from "./firm-data-ops";
import { Button } from "../../components/ui";

type HoursSlot = { open: string; close: string } | null;
type FirmSettings = {
  organization_id: string;
  name: string;
  jurisdiction: string | null;
  country: string | null;
  currency: string | null;
  timezone: string;
  locale: string;
  default_assignee: string | null;
  business_hours: Record<string, HoursSlot>;
  settings_version: number;
};
type Service = { id: string; code: string; name: string; active: boolean; version: number };
type Template = {
  id: string;
  name: string;
  channel: "whatsapp" | "email" | "internal";
  body: string;
  meta_template_name: string | null;
  language: string;
  version: number;
  supersedes_id: string | null;
  approved_by: string | null;
  approved_at: string | null;
  superseded: boolean;
};
type Member = { id: string; name: string };

const WEEKDAYS = [
  { key: "mon", label: "Monday" },
  { key: "tue", label: "Tuesday" },
  { key: "wed", label: "Wednesday" },
  { key: "thu", label: "Thursday" },
  { key: "fri", label: "Friday" },
  { key: "sat", label: "Saturday" },
  { key: "sun", label: "Sunday" },
] as const;

export function FirmSettingsPanel({ firmId, onFirmUpdated }: {
  firmId: string;
  onFirmUpdated?: (firm: FirmSettings) => void;
}) {
  const base = `/api/firm-workspaces/${encodeURIComponent(firmId)}`;
  const [settings, setSettings] = useState<FirmSettings | null>(null);
  const [services, setServices] = useState<Service[] | null>(null);
  const [templates, setTemplates] = useState<Template[] | null>(null);
  const [members, setMembers] = useState<Member[]>([]);
  const [capabilities, setCapabilities] = useState<string[]>([]);
  const [revision, setRevision] = useState<Template | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [busy, setBusy] = useState(false);

  const canWrite = capabilities.includes("firm:settings:write");
  const isOwner = capabilities.includes("firm:billing:manage");

  const load = useCallback(async (signal?: AbortSignal) => {
    setError("");
    const init: RequestInit = { cache: "no-store", signal };
    const [settingsRes, servicesRes, templatesRes, capsRes] = await Promise.all([
      fetch(base + "/settings", init),
      fetch(base + "/services", init),
      fetch(base + "/templates", init),
      fetch(base + "/capabilities", init),
    ]);
    if (settingsRes.status === 403 || servicesRes.status === 403) {
      if (!signal?.aborted) setLoading(false);
      return;
    }
    if (!settingsRes.ok || !servicesRes.ok || !templatesRes.ok || !capsRes.ok) {
      throw new Error("Unable to load firm settings.");
    }
    const [settingsData, servicesData, templatesData, capsData] = await Promise.all([
      settingsRes.json(),
      servicesRes.json(),
      templatesRes.json(),
      capsRes.json(),
    ]);
    let assigneeRows: Member[] = [];
    if (capsData.includes("firm:enquiries:write")) {
      const rosterRes = await fetch(base + "/matter-assignees", init);
      if (rosterRes.ok) assigneeRows = await rosterRes.json();
    }
    if (!signal?.aborted) {
      setSettings(settingsData);
      setServices(servicesData);
      setTemplates(templatesData);
      setCapabilities(capsData);
      setMembers(assigneeRows);
      setLoading(false);
    }
  }, [base]);

  useEffect(() => {
    const controller = new AbortController();
    void load(controller.signal).catch(cause => {
      if (!controller.signal.aborted) {
        setError(cause instanceof Error ? cause.message : "Unable to load firm settings.");
        setLoading(false);
      }
    });
    return () => controller.abort();
  }, [load]);

  async function saveProfile(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!settings) return;
    const fields = new FormData(event.currentTarget);
    const businessHours: Record<string, HoursSlot> = {};
    for (const day of WEEKDAYS) {
      const open = String(fields.get(`open_${day.key}`) ?? "").trim();
      const close = String(fields.get(`close_${day.key}`) ?? "").trim();
      const closed = fields.get(`closed_${day.key}`) === "on";
      if (closed) businessHours[day.key] = null;
      else if (open && close) businessHours[day.key] = { open, close };
    }
    setBusy(true);
    setError("");
    setNotice("");
    try {
      const response = await fetch(base + "/settings", {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          name: fields.get("name"),
          jurisdiction: fields.get("jurisdiction"),
          country: fields.get("country") || null,
          currency: fields.get("currency"),
          timezone: fields.get("timezone"),
          locale: fields.get("locale"),
          default_assignee: fields.get("default_assignee") || null,
          business_hours: businessHours,
          settings_version: settings.settings_version,
        }),
      });
      const data = await response.json().catch(() => null);
      if (!response.ok) throw new Error(typeof data?.detail === "string" ? data.detail : "Unable to save settings.");
      setSettings(data);
      onFirmUpdated?.(data);
      setNotice("Firm settings saved.");
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Unable to save settings.");
    } finally {
      setBusy(false);
    }
  }

  async function createService(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = event.currentTarget;
    const fields = Object.fromEntries(new FormData(form));
    setBusy(true);
    setError("");
    setNotice("");
    try {
      const response = await fetch(base + "/services", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ code: fields.code, name: fields.name, active: true }),
      });
      const data = await response.json().catch(() => null);
      if (!response.ok) throw new Error(typeof data?.detail === "string" ? data.detail : "Unable to create service.");
      setServices(rows => [...(rows ?? []), data]);
      form.reset();
      setNotice("Service added.");
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Unable to create service.");
    } finally {
      setBusy(false);
    }
  }

  async function updateService(service: Service, active: boolean, name: string) {
    setBusy(true);
    setError("");
    setNotice("");
    try {
      const response = await fetch(base + "/services/" + encodeURIComponent(service.id), {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ name, active, version: service.version }),
      });
      const data = await response.json().catch(() => null);
      if (!response.ok) throw new Error(typeof data?.detail === "string" ? data.detail : "Unable to update service.");
      setServices(rows => (rows ?? []).map(row => row.id === data.id ? data : row));
      setNotice("Service updated.");
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Unable to update service.");
    } finally {
      setBusy(false);
    }
  }

  async function saveTemplate(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = event.currentTarget;
    const fields = Object.fromEntries(new FormData(form));
    setBusy(true);
    setError("");
    setNotice("");
    try {
      const response = await fetch(base + "/templates", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          name: fields.name,
          channel: fields.channel,
          body: fields.body,
          meta_template_name: fields.meta_template_name || null,
          language: fields.language || "en",
          supersedes_id: revision?.id ?? null,
        }),
      });
      const data = await response.json().catch(() => null);
      if (!response.ok) throw new Error(typeof data?.detail === "string" ? data.detail : "Unable to save template.");
      setTemplates(rows => [data, ...(rows ?? [])]);
      setRevision(null);
      form.reset();
      setNotice("Template draft saved.");
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Unable to save template.");
    } finally {
      setBusy(false);
    }
  }

  async function approveTemplate(template: Template) {
    setBusy(true);
    setError("");
    setNotice("");
    try {
      const response = await fetch(base + "/templates/" + encodeURIComponent(template.id) + "/approve", {
        method: "PATCH",
      });
      const data = await response.json().catch(() => null);
      if (!response.ok) throw new Error(typeof data?.detail === "string" ? data.detail : "Unable to approve template.");
      await load();
      setNotice("Template approved.");
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Unable to approve template.");
    } finally {
      setBusy(false);
    }
  }

  async function suspendFirm() {
    if (!window.confirm("Suspend this firm workspace? Members will lose access until an owner unsuspends it.")) return;
    setBusy(true);
    setError("");
    try {
      const response = await fetch(base + "/suspension", {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ suspended: true }),
      });
      const data = await response.json().catch(() => null);
      if (!response.ok) throw new Error(typeof data?.detail === "string" ? data.detail : "Unable to suspend firm.");
      setNotice("Firm suspended.");
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Unable to suspend firm.");
    } finally {
      setBusy(false);
    }
  }

  if (loading) return <section className="rounded-lg border border-slate-200 bg-white p-5"><p role="status">Loading firm configuration…</p></section>;
  if (!settings) return error ? <section className="rounded-lg border border-slate-200 bg-white p-5">
    <p role="alert">{error}</p>
    <Button type="button" onClick={() => void load()}>Retry</Button>
  </section> : null;

  return <section className="space-y-6 rounded-lg border border-slate-200 bg-white p-5">
    <div className="flex flex-wrap items-center justify-between gap-2">
      <h2 className="text-lg font-semibold">Firm configuration</h2>
      <Button type="button" disabled={busy} onClick={() => void load()}>Reload settings</Button>
    </div>
    {error && <p role="alert">{error}</p>}
    {notice && <p role="status">{notice}</p>}

    {canWrite && <form key={settings.settings_version} className="space-y-4" onSubmit={event => void saveProfile(event)}>
      <div className="grid gap-3 sm:grid-cols-2">
        <label className="field">Firm name<input name="name" defaultValue={settings.name} maxLength={255} required /></label>
        <label className="field">Jurisdiction<input name="jurisdiction" defaultValue={settings.jurisdiction ?? "GB"} pattern="[A-Z]{2}" required /></label>
        <label className="field">Country<input name="country" defaultValue={settings.country ?? ""} pattern="[A-Z]{2}" /></label>
        <label className="field">Currency<input name="currency" defaultValue={settings.currency ?? "GBP"} pattern="[A-Z]{3}" required /></label>
        <label className="field">Time zone<input name="timezone" defaultValue={settings.timezone} required /></label>
        <label className="field">Locale<input name="locale" defaultValue={settings.locale} required /></label>
        <label className="field">Default enquiry assignee<select name="default_assignee" defaultValue={settings.default_assignee ?? ""}>
          <option value="">Unassigned</option>
          {members.map(member => <option key={member.id} value={member.id}>{member.name}</option>)}
        </select></label>
      </div>
      <fieldset className="space-y-2 rounded border border-slate-200 p-3">
        <legend className="px-1 text-sm font-medium">Business hours (24h)</legend>
        {WEEKDAYS.map(day => {
          const slot = settings.business_hours?.[day.key];
          return <div key={day.key} className="flex flex-wrap items-center gap-3 text-sm">
            <span className="w-24 font-medium">{day.label}</span>
            <label className="flex items-center gap-1">
              <input type="checkbox" name={`closed_${day.key}`} defaultChecked={slot === null} /> Closed
            </label>
            <label>Open <input type="time" name={`open_${day.key}`} defaultValue={slot?.open ?? ""} /></label>
            <label>Close <input type="time" name={`close_${day.key}`} defaultValue={slot?.close ?? ""} /></label>
          </div>;
        })}
      </fieldset>
      <Button type="submit" disabled={busy}>Save firm settings</Button>
    </form>}

    <div className="space-y-3 border-t pt-4">
      <h3 className="font-semibold">Services</h3>
      {!services?.length ? <p>No services configured yet.</p> : <ul className="divide-y">
        {services.map(service => <li key={service.id} className="flex flex-wrap items-center justify-between gap-2 py-2">
          <span><strong>{service.code}</strong> · {service.name} ({service.active ? "Active" : "Inactive"})</span>
          {canWrite && <Button type="button" disabled={busy} onClick={() => void updateService(service, !service.active, service.name)}>
            {service.active ? "Deactivate" : "Activate"}
          </Button>}
        </li>)}
      </ul>}
      {canWrite && <form className="flex flex-wrap items-end gap-3" onSubmit={event => void createService(event)}>
        <label className="field">Service code<input name="code" pattern="[A-Za-z0-9_-]+" maxLength={64} required /></label>
        <label className="field">Service name<input name="name" maxLength={255} required /></label>
        <Button type="submit" disabled={busy}>Add service</Button>
      </form>}
    </div>

    <div className="space-y-3 border-t pt-4">
      <h3 className="font-semibold">Response templates</h3>
      {!templates?.length ? <p>No templates yet.</p> : <ul className="divide-y">
        {templates.map(template => <li key={template.id} className="space-y-1 py-2">
          <p className="font-medium">
            {template.name} · v{template.version} · {template.channel}
            {template.approved_at ? (template.superseded ? " · Superseded" : " · Approved") : " · Draft"}
          </p>
          <p className="whitespace-pre-wrap text-sm">{template.body}</p>
          {canWrite && !template.approved_at && (
            <Button type="button" disabled={busy} onClick={() => void approveTemplate(template)}>Approve template</Button>
          )}
          {canWrite && template.approved_at && !template.superseded && (
            <Button type="button" disabled={busy} onClick={() => setRevision(template)}>Revise template</Button>
          )}
        </li>)}
      </ul>}
      {canWrite && <form key={revision?.id ?? "new-template"} className="space-y-2" onSubmit={event => void saveTemplate(event)}>
        <h4 className="font-medium">{revision ? `Revise ${revision.name}` : "New template draft"}</h4>
        <div className="grid gap-3 sm:grid-cols-3">
          <label className="field">Name<input name="name" defaultValue={revision?.name ?? ""} maxLength={255} required /></label>
          <label className="field">Channel<select name="channel" defaultValue={revision?.channel ?? "whatsapp"}>
            <option value="whatsapp">WhatsApp</option>
            <option value="email">Email</option>
            <option value="internal">Internal</option>
          </select></label>
          <label className="field">Language<input name="language" defaultValue={revision?.language ?? "en"} maxLength={20} required /></label>
        </div>
        <label className="field">Meta template name (optional)<input name="meta_template_name" defaultValue={revision?.meta_template_name ?? ""} maxLength={128} /></label>
        <label className="field">Template body<textarea name="body" defaultValue={revision?.body ?? ""} rows={3} maxLength={12000} required /></label>
        <div className="flex gap-2">
          <Button type="submit" disabled={busy}>Save template draft</Button>
          {revision && <Button type="button" disabled={busy} onClick={() => setRevision(null)}>Cancel revision</Button>}
        </div>
      </form>}
    </div>

    <FirmDataOps firmId={firmId} canWrite={canWrite} isOwner={isOwner} />

    {isOwner && <div className="border-t pt-4">
      <Button type="button" disabled={busy} onClick={() => void suspendFirm()}>Suspend firm workspace</Button>
    </div>}
  </section>;
}
