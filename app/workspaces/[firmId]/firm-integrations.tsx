"use client";

import { useCallback, useEffect, useState, type FormEvent } from "react";
import { Button } from "../../components/ui";

type ConnStatus = "not_started" | "authorization_pending" | "verifying" | "connected" | "degraded" | "disconnected";
type WhatsappStatus = {
  status: ConnStatus;
  external_account_id: string | null;
  scopes: string[];
  last_verified_at: string | null;
  last_error: string | null;
  auto_ack_enabled: boolean;
  auto_ack_template_id: string | null;
};
type Grant = { id: string; resource_type: string; external_id: string; display_name: string };
type IntegrationHealth = {
  provider: "asana" | "sharepoint";
  status: ConnStatus;
  scopes: string[];
  last_verified_at: string | null;
  last_error: string | null;
  grants: Grant[];
  backlog: Record<string, number>;
};
type Template = { id: string; name: string; channel: string; approved_at: string | null; superseded: boolean };

const STATUS_LABELS: Record<ConnStatus, string> = {
  not_started: "Not started",
  authorization_pending: "Authorization pending",
  verifying: "Verifying",
  connected: "Connected",
  degraded: "Degraded",
  disconnected: "Disconnected",
};

export function FirmIntegrations({ firmId }: { firmId: string }) {
  const base = `/api/firm-workspaces/${encodeURIComponent(firmId)}`;
  const [wa, setWa] = useState<WhatsappStatus | null>(null);
  const [health, setHealth] = useState<IntegrationHealth[]>([]);
  const [templates, setTemplates] = useState<Template[]>([]);
  const [canManage, setCanManage] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  const metaConfigured = Boolean(process.env.NEXT_PUBLIC_META_APP_ID && process.env.NEXT_PUBLIC_META_CONFIG_ID);

  const load = useCallback(async (signal?: AbortSignal) => {
    const init: RequestInit = { cache: "no-store", signal };
    const [waRes, healthRes, capRes, tplRes] = await Promise.all([
      fetch(`${base}/whatsapp/status`, init),
      fetch(`${base}/integrations/health`, init),
      fetch(`${base}/capabilities`, init),
      fetch(`${base}/templates`, init),
    ]);
    if (!waRes.ok || !healthRes.ok || !capRes.ok) throw new Error("Unable to load integrations.");
    const [waData, healthData, caps] = await Promise.all([waRes.json(), healthRes.json(), capRes.json()]);
    const tplData = tplRes.ok ? await tplRes.json() : [];
    if (!signal?.aborted) {
      setWa(waData);
      setHealth(healthData);
      setCanManage(caps.includes("firm:integrations:manage"));
      setTemplates((tplData as Template[]).filter(t => t.channel === "whatsapp" && t.approved_at && !t.superseded));
    }
  }, [base]);

  useEffect(() => {
    const controller = new AbortController();
    void load(controller.signal).catch(cause => {
      if (!controller.signal.aborted) setError(cause instanceof Error ? cause.message : "Unable to load integrations.");
    });
    return () => controller.abort();
  }, [load]);

  async function disconnectWhatsapp() {
    if (!window.confirm("Disconnect WhatsApp? Pending outbound jobs will be blocked.")) return;
    setBusy(true);
    setError("");
    setNotice("");
    try {
      const res = await fetch(`${base}/whatsapp/disconnect`, { method: "POST" });
      if (!res.ok) throw new Error("Unable to disconnect WhatsApp.");
      await load();
      setNotice("WhatsApp disconnected.");
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Unable to disconnect WhatsApp.");
    } finally {
      setBusy(false);
    }
  }

  async function saveAutoAck(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    setBusy(true);
    setError("");
    setNotice("");
    try {
      const res = await fetch(`${base}/whatsapp/auto-ack`, {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          enabled: form.get("enabled") === "on",
          template_id: form.get("template_id") || null,
        }),
      });
      const data = await res.json().catch(() => null);
      if (!res.ok) throw new Error(typeof data?.detail === "string" ? data.detail : "Unable to save auto-acknowledgement.");
      await load();
      setNotice("Auto-acknowledgement settings saved.");
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Unable to save auto-acknowledgement.");
    } finally {
      setBusy(false);
    }
  }

  async function startComposio(provider: "asana" | "sharepoint") {
    setBusy(true);
    setError("");
    setNotice("");
    try {
      const res = await fetch(`${base}/integrations/${provider}/connect`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ callback_url: window.location.href }),
      });
      const data = await res.json().catch(() => null);
      if (!res.ok) throw new Error(typeof data?.detail === "string" ? data.detail : `Unable to connect ${provider}.`);
      if (data.redirect_url) {
        window.open(data.redirect_url, "_blank", "noopener,noreferrer");
      }
      await load();
      setNotice(`Started ${provider} authorization.`);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : `Unable to connect ${provider}.`);
    } finally {
      setBusy(false);
    }
  }

  async function disconnectProvider(provider: "asana" | "sharepoint") {
    if (!window.confirm(`Disconnect ${provider}? Pending jobs and resource grants will be revoked.`)) return;
    setBusy(true);
    setError("");
    try {
      const res = await fetch(`${base}/integrations/${provider}/disconnect`, { method: "POST" });
      if (!res.ok) throw new Error(`Unable to disconnect ${provider}.`);
      await load();
      setNotice(`${provider} disconnected.`);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : `Unable to disconnect ${provider}.`);
    } finally {
      setBusy(false);
    }
  }

  async function addGrant(event: FormEvent<HTMLFormElement>, provider: "asana" | "sharepoint") {
    event.preventDefault();
    const form = event.currentTarget;
    const fields = new FormData(form);
    setBusy(true);
    setError("");
    try {
      const res = await fetch(`${base}/integrations/${provider}/grants`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          resource_type: provider === "asana" ? "project" : "folder",
          external_id: fields.get("external_id"),
          display_name: fields.get("display_name"),
        }),
      });
      const data = await res.json().catch(() => null);
      if (!res.ok) throw new Error(typeof data?.detail === "string" ? data.detail : "Could not verify resource grant.");
      form.reset();
      await load();
      setNotice("Resource grant verified and activated.");
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Could not verify resource grant.");
    } finally {
      setBusy(false);
    }
  }

  async function revokeGrant(provider: "asana" | "sharepoint", grantId: string) {
    setBusy(true);
    setError("");
    try {
      const res = await fetch(`${base}/integrations/${provider}/grants/${encodeURIComponent(grantId)}`, {
        method: "DELETE",
      });
      if (!res.ok) throw new Error("Unable to revoke resource grant.");
      await load();
      setNotice("Resource grant revoked.");
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Unable to revoke resource grant.");
    } finally {
      setBusy(false);
    }
  }

  return <section className="space-y-4 rounded-lg border border-slate-200 bg-white p-5">
    <h2 className="text-lg font-semibold">Integrations and connection health</h2>
    {error && <p role="alert">{error}</p>}
    {notice && <p role="status">{notice}</p>}
    {!wa && !error && <p role="status">Loading integration status…</p>}

    {wa && <div className="space-y-3 rounded border border-slate-200 p-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h3 className="font-semibold">WhatsApp Business (Meta)</h3>
          <p className="text-sm">Status: <strong>{STATUS_LABELS[wa.status]}</strong></p>
        </div>
        {canManage && wa.status === "connected" && (
          <Button type="button" disabled={busy} onClick={() => void disconnectWhatsapp()}>Disconnect</Button>
        )}
      </div>
      {wa.external_account_id && <p className="text-sm">Phone number ID: {wa.external_account_id}</p>}
      {wa.last_error && <p className="text-sm text-red-700">{wa.last_error}</p>}
      <p className="text-xs text-slate-600">
        Connecting WhatsApp routes future inbound and outbound messages for the selected business number. Historical personal WhatsApp chats are not imported.
      </p>
      {canManage && wa.status !== "connected" && (
        metaConfigured
          ? <p className="text-sm">Meta Embedded Signup is configured for this deployment.</p>
          : <p className="text-sm text-slate-600">Meta Embedded Signup is not configured for this deployment.</p>
      )}
      {canManage && <form className="space-y-2 border-t pt-3" onSubmit={event => void saveAutoAck(event)}>
        <label className="flex items-center gap-2 text-sm">
          <input type="checkbox" name="enabled" defaultChecked={wa.auto_ack_enabled} />
          Enable opt-in business-hours auto-acknowledgement for new WhatsApp enquiries
        </label>
        <label className="field">Approved WhatsApp template
          <select name="template_id" defaultValue={wa.auto_ack_template_id ?? ""}>
            <option value="">None</option>
            {templates.map(tpl => <option key={tpl.id} value={tpl.id}>{tpl.name}</option>)}
          </select>
        </label>
        <Button type="submit" disabled={busy}>Save auto-acknowledgement</Button>
      </form>}
    </div>}

    {health.map(item => <div key={item.provider} className="space-y-3 rounded border border-slate-200 p-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h3 className="font-semibold capitalize">{item.provider} (Composio)</h3>
          <p className="text-sm">Status: <strong>{STATUS_LABELS[item.status]}</strong></p>
        </div>
        {canManage && (item.status === "connected"
          ? <Button type="button" disabled={busy} onClick={() => void disconnectProvider(item.provider)}>Disconnect</Button>
          : <Button type="button" disabled={busy} onClick={() => void startComposio(item.provider)}>Connect {item.provider}</Button>)}
      </div>
      {item.last_error && <p className="text-sm text-red-700">{item.last_error}</p>}
      <p className="text-xs text-slate-600">
        Job backlog: pending {item.backlog.pending ?? 0} · failed {item.backlog.failed ?? 0} · blocked {item.backlog.blocked ?? 0}
      </p>
      {item.grants.length > 0 && <ul className="divide-y text-sm">
        {item.grants.map(grant => <li key={grant.id} className="flex items-center justify-between gap-2 py-1">
          <span>{grant.display_name} ({grant.resource_type}: {grant.external_id})</span>
          {canManage && <Button type="button" disabled={busy} onClick={() => void revokeGrant(item.provider, grant.id)}>Revoke</Button>}
        </li>)}
      </ul>}
      {canManage && item.status === "connected" && <form className="flex flex-wrap items-end gap-2 border-t pt-2" onSubmit={event => void addGrant(event, item.provider)}>
        <label className="field">Resource ID<input name="external_id" maxLength={255} required /></label>
        <label className="field">Display name<input name="display_name" maxLength={255} required /></label>
        <Button type="submit" disabled={busy}>Verify & grant</Button>
      </form>}
    </div>)}
  </section>;
}
