"use client";

import { useCallback, useEffect, useState, type FormEvent } from "react";
import { Button } from "../../components/ui";

type Billing = {
  plan: string;
  status: string;
  seats: number;
  used_seats: number;
  whatsapp_numbers: number;
  used_whatsapp_numbers: number;
  ai_monthly_budget: number;
  ai_spent_month: number;
  invoice_reference: string | null;
  support_email: string;
};

type SupportGrant = {
  id: string;
  support_user_id: string;
  scope: string;
  expires_at: string;
  active: boolean;
};

export function FirmBilling({ firmId }: { firmId: string }) {
  const base = `/api/firm-workspaces/${encodeURIComponent(firmId)}`;
  const [billing, setBilling] = useState<Billing | null>(null);
  const [grants, setGrants] = useState<SupportGrant[] | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  const load = useCallback(async (signal?: AbortSignal) => {
    const init: RequestInit = { cache: "no-store", signal };
    const [bRes, gRes] = await Promise.all([
      fetch(`${base}/billing`, init),
      fetch(`${base}/support-grants`, init),
    ]);
    if (!bRes.ok) throw new Error("Unable to load plan and usage.");
    const bData = await bRes.json();
    const gData = gRes.ok ? await gRes.json() : null;
    if (!signal?.aborted) {
      setBilling(bData);
      setGrants(gData);
    }
  }, [base]);

  useEffect(() => {
    const controller = new AbortController();
    void load(controller.signal).catch(cause => {
      if (!controller.signal.aborted) setError(cause instanceof Error ? cause.message : "Unable to load billing.");
    });
    return () => controller.abort();
  }, [load]);

  async function createGrant(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = event.currentTarget;
    const fields = new FormData(form);
    setBusy(true);
    setError("");
    setNotice("");
    try {
      const res = await fetch(`${base}/support-grants`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          support_user_id: fields.get("support_user_id"),
          scope: fields.get("scope"),
          ttl_hours: Number(fields.get("ttl_hours") || 24),
        }),
      });
      const data = await res.json().catch(() => null);
      if (!res.ok) throw new Error(typeof data?.detail === "string" ? data.detail : "Unable to grant support access.");
      form.reset();
      await load();
      setNotice("Time-boxed support access granted.");
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Unable to grant support access.");
    } finally {
      setBusy(false);
    }
  }

  async function revokeGrant(id: string) {
    setBusy(true);
    setError("");
    try {
      const res = await fetch(`${base}/support-grants/${encodeURIComponent(id)}`, { method: "DELETE" });
      if (!res.ok) throw new Error("Unable to revoke support grant.");
      await load();
      setNotice("Support access revoked.");
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Unable to revoke support grant.");
    } finally {
      setBusy(false);
    }
  }

  if (!billing && !error) return <section className="rounded-lg border border-slate-200 bg-white p-5"><p role="status">Loading plan and usage…</p></section>;

  return <section className="space-y-4 rounded-lg border border-slate-200 bg-white p-5">
    <h2 className="text-lg font-semibold">Plan, usage, and support</h2>
    {error && <p role="alert">{error}</p>}
    {notice && <p role="status">{notice}</p>}
    {billing && <dl className="grid grid-cols-2 gap-3 sm:grid-cols-3 text-sm">
      <div><dt>Plan</dt><dd className="capitalize font-medium">{billing.plan} ({billing.status})</dd></div>
      <div><dt>Seats</dt><dd>{billing.used_seats} / {billing.seats}</dd></div>
      <div><dt>WhatsApp numbers</dt><dd>{billing.used_whatsapp_numbers} / {billing.whatsapp_numbers}</dd></div>
      <div><dt>AI monthly usage</dt><dd>{billing.ai_spent_month} / {billing.ai_monthly_budget}</dd></div>
      {billing.invoice_reference && <div><dt>Invoice reference</dt><dd>{billing.invoice_reference}</dd></div>}
      <div><dt>Support contact</dt><dd><a className="underline" href={`mailto:${billing.support_email}`}>{billing.support_email}</a></dd></div>
    </dl>}

    {grants !== null && <div className="space-y-3 border-t pt-3">
      <h3 className="font-semibold">Time-boxed vendor support access</h3>
      {grants.length > 0 && <ul className="divide-y text-sm">
        {grants.map(g => <li key={g.id} className="flex items-center justify-between gap-2 py-1">
          <span>{g.support_user_id} · {g.scope} · {g.active ? `Expires ${new Date(g.expires_at).toLocaleString()}` : "Inactive"}</span>
          {g.active && <Button type="button" disabled={busy} onClick={() => void revokeGrant(g.id)}>Revoke</Button>}
        </li>)}
      </ul>}
      <form className="flex flex-wrap items-end gap-2" onSubmit={event => void createGrant(event)}>
        <label className="field">Support user ID<input name="support_user_id" maxLength={128} required /></label>
        <label className="field">Scope<select name="scope">
          <option value="metadata">Metadata only</option>
          <option value="content">Content diagnostics</option>
        </select></label>
        <label className="field">Hours (1-72)<input type="number" name="ttl_hours" min={1} max={72} defaultValue={24} required /></label>
        <Button type="submit" disabled={busy}>Grant support access</Button>
      </form>
    </div>}
  </section>;
}
