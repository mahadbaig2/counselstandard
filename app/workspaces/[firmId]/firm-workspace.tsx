"use client";

import Link from "next/link";
import { FirmBilling } from "./firm-billing";
import { FirmKnowledge } from "./firm-knowledge";
import { FirmCrm } from "./firm-crm";
import { FirmInbox } from "./firm-inbox";
import { FirmIntegrations } from "./firm-integrations";
import { FirmOperations } from "./firm-operations";
import { FirmSettingsPanel } from "./firm-settings";
import { FirmTeam } from "./firm-team";
import { FirmWebsiteIntake } from "./firm-website-intake";
import { useEffect, useState } from "react";

type Firm = {
  name: string;
  jurisdiction: string | null;
  country?: string | null;
  timezone: string;
  locale: string;
  currency: string | null;
};

export function FirmWorkspace({ firmId }: { firmId: string }) {
  const [firm, setFirm] = useState<Firm | null>(null);
  const [error, setError] = useState("");
  useEffect(() => {
    const controller = new AbortController();
    fetch(`/api/firm-workspaces/${encodeURIComponent(firmId)}`, { cache: "no-store", signal: controller.signal })
      .then(async (response) => {
        if (!response.ok) throw new Error(response.status === 404 ? "Firm not found." : "Unable to load this firm.");
        setFirm(await response.json());
      })
      .catch((cause) => { if (!controller.signal.aborted) setError(cause.message); });
    return () => controller.abort();
  }, [firmId]);

  return <main className="mx-auto max-w-4xl space-y-5 px-6 py-10">
    <Link href="/workspaces">Your firms</Link>
    {error && <p role="alert">{error}</p>}
    {!firm && !error && <p role="status">Loading firm…</p>}
    {firm && <section className="space-y-4 rounded-lg border border-slate-200 bg-white p-6">
      <h1 className="text-2xl font-semibold">{firm.name}</h1>
      <p>Firm workspace preview. Use fictional data only.</p>
      <dl className="grid gap-4 sm:grid-cols-2">
        <div><dt>Country</dt><dd>{firm.country ?? firm.jurisdiction}</dd></div>
        <div><dt>Time zone</dt><dd>{firm.timezone}</dd></div>
        <div><dt>Locale</dt><dd>{firm.locale}</dd></div>
        <div><dt>Currency</dt><dd>{firm.currency}</dd></div>
      </dl>
    </section>}
    {firm && <FirmCrm key={firmId} firmId={firmId} />}
    {firm && <FirmInbox key={`inbox-${firmId}`} firmId={firmId} />}
    {firm && <FirmKnowledge key={firmId} firmId={firmId} />}
    {firm && <FirmIntegrations key={`int-${firmId}`} firmId={firmId} />}
    {firm && <FirmSettingsPanel key={`settings-${firmId}`} firmId={firmId} onFirmUpdated={setFirm} />}
    {firm && <FirmOperations key={`ops-${firmId}`} firmId={firmId} />}
    {firm && <FirmBilling key={`billing-${firmId}`} firmId={firmId} />}
    {firm && <FirmTeam key={firmId} firmId={firmId} />}
    {firm && <FirmWebsiteIntake key={firmId} firmId={firmId} />}
  </main>;
}
