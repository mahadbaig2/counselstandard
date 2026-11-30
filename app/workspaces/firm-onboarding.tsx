"use client";

import Link from "next/link";
import { useEffect, useState, type FormEvent } from "react";
import { Button } from "../components/ui";

type Firm = { organization_id: string; name: string; timezone: string; currency: string };

export function FirmOnboarding() {
  const [firms, setFirms] = useState<Firm[] | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    const controller = new AbortController();
    fetch("/api/firm-workspaces", { cache: "no-store", signal: controller.signal })
      .then(async (response) => {
        if (!response.ok) throw new Error("Unable to load your firm workspaces.");
        setFirms(await response.json());
      })
      .catch((cause) => {
        if (!controller.signal.aborted) setError(cause.message);
      });
    return () => controller.abort();
  }, []);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setBusy(true);
    setError("");
    const fields = Object.fromEntries(new FormData(event.currentTarget));
    try {
      const response = await fetch("/api/firm-workspaces", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(fields),
      });
      if (!response.ok) {
        const payload = await response.json().catch(() => null);
        throw new Error(typeof payload?.detail === "string" ? payload.detail : "Check the firm details and try again.");
      }
      setFirms([await response.json()]);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Could not create the firm workspace.");
    } finally {
      setBusy(false);
    }
  }

  return <main className="auth-shell"><section className="auth-card">
    <Link href="/overview" className="wordmark">Counsel Standard<span>Workspace setup</span></Link>
    <h1>{firms?.length ? "Your firms" : "Create a firm workspace"}</h1>
    {error && <p role="alert" className="auth-error">{error}</p>}
    {!firms && !error && <p role="status">Loading your firms…</p>}
    {firms?.length ? <ul>{firms.map(firm => <li key={firm.organization_id}>
      <Link href={`/workspaces/${firm.organization_id}`}>{firm.name}</Link>
      <p>{firm.timezone} · {firm.currency}</p>
    </li>)}</ul> : null}
    {firms?.length === 0 && <form onSubmit={submit}>
      <div className="field"><label htmlFor="firm-name">Firm name</label><input id="firm-name" name="name" required maxLength={255} /></div>
      <div className="field"><label htmlFor="firm-country">Country code</label><input id="firm-country" name="jurisdiction" placeholder="GB" pattern="[A-Z]{2}" required /></div>
      <div className="field"><label htmlFor="firm-timezone">Time zone</label><input id="firm-timezone" name="timezone" placeholder="Europe/London" defaultValue={Intl.DateTimeFormat().resolvedOptions().timeZone} required /></div>
      <div className="field"><label htmlFor="firm-locale">Locale</label><input id="firm-locale" name="locale" placeholder="en-GB" defaultValue="en" required /></div>
      <div className="field"><label htmlFor="firm-currency">Currency code</label><input id="firm-currency" name="currency" placeholder="GBP" pattern="[A-Z]{3}" required /></div>
      <label className="flex items-start gap-2 py-3"><input type="checkbox" name="preview_acknowledgement" value="fictional-preview-v1" required /> I will use fictional data only during the preview.</label>
      <Button variant="primary" type="submit" disabled={busy}>{busy ? "Creating…" : "Create workspace"}</Button>
    </form>}
    <Link href="/overview">Open the fictional CRM</Link>
  </section></main>;
}
