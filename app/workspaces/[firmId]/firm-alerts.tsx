"use client";

import { useCallback, useEffect, useState } from "react";
import { Button } from "../../components/ui";

type Alert = {
  id: string;
  kind: "website_received" | "enquiry_assigned" | "intake_failed";
  enquiry_id: string | null;
  detail: string | null;
  created_at: string;
};

const ALERT_LABELS: Record<Alert["kind"], string> = {
  website_received: "New website enquiry",
  enquiry_assigned: "Enquiry assigned to you",
  intake_failed: "Website intake failed",
};

export function FirmAlerts({ firmId, openEnquiry }: { firmId: string; openEnquiry: (id: string) => void }) {
  const base = "/api/firm-workspaces/" + encodeURIComponent(firmId) + "/alerts";
  const [alerts, setAlerts] = useState<Alert[]>([]);
  const [error, setError] = useState("");
  const [marking, setMarking] = useState("");

  const load = useCallback(async (signal: AbortSignal) => {
    try {
      const response = await fetch(base, { cache: "no-store", signal });
      if (!response.ok) throw new Error();
      const rows: Alert[] = await response.json();
      if (signal.aborted) return;
      setAlerts(rows);
      setError("");
    } catch {
      if (!signal.aborted) setError("Unable to load notifications.");
    }
  }, [base]);

  useEffect(() => {
    const controller = new AbortController();
    void load(controller.signal);
    const timer = window.setInterval(() => {
      if (document.visibilityState === "visible") void load(controller.signal);
    }, 30000);
    return () => {
      controller.abort();
      window.clearInterval(timer);
    };
  }, [load]);

  async function acknowledge(id: string) {
    setMarking(id);
    setError("");
    try {
      const response = await fetch(base + "/" + encodeURIComponent(id) + "/read", { method: "PATCH" });
      if (!response.ok) throw new Error();
      setAlerts(rows => rows.filter(row => row.id !== id));
    } catch {
      setError("Unable to mark this notification as read.");
    } finally {
      setMarking("");
    }
  }

  return <section className="space-y-3 rounded-lg border border-slate-200 bg-white p-5">
    <h2 className="text-lg font-semibold">Notifications</h2>
    {error && <p role="alert">{error}</p>}
    {!error && alerts.length === 0 && <p>No unread notifications.</p>}
    {alerts.length > 0 && <ul className="divide-y">{alerts.map(alert => <li key={alert.id} className="flex flex-wrap items-center justify-between gap-3 py-3">
      <div>
        <p className="font-semibold">{ALERT_LABELS[alert.kind] ?? alert.kind}</p>
        {alert.detail && <p className="text-sm text-slate-700">{alert.detail}</p>}
        <time className="text-sm" dateTime={alert.created_at}>{new Date(alert.created_at).toLocaleString()}</time>
      </div>
      <div className="flex flex-wrap gap-2">
        {alert.enquiry_id && <Button type="button" onClick={() => openEnquiry(alert.enquiry_id!)}>View enquiry</Button>}
        <Button type="button" disabled={Boolean(marking)} onClick={() => void acknowledge(alert.id)}>Mark as read</Button>
      </div>
    </li>)}</ul>}
  </section>;
}
