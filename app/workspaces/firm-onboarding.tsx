"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState, type FormEvent } from "react";
import { NeonSignOut } from "../components/neon-account-form";
import { Button } from "../components/ui";

type Firm = {
  organization_id: string;
  name: string;
  jurisdiction: string | null;
  country?: string | null;
  timezone: string;
  locale: string;
  currency: string | null;
};

export function FirmOnboarding() {
  const router = useRouter();
  const [firms, setFirms] = useState<Firm[] | null>(null);
  const [showCreate, setShowCreate] = useState(false);
  const [step, setStep] = useState<1 | 2>(1);
  const [name, setName] = useState("");
  const [jurisdiction, setJurisdiction] = useState("GB");
  const [timezone, setTimezone] = useState(() => Intl.DateTimeFormat().resolvedOptions().timeZone || "Europe/London");
  const [locale, setLocale] = useState("en-GB");
  const [currency, setCurrency] = useState("GBP");
  const [acceptedTerms, setAcceptedTerms] = useState(false);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    const controller = new AbortController();
    fetch("/api/firm-workspaces", { cache: "no-store", signal: controller.signal })
      .then(async (response) => {
        if (!response.ok) throw new Error("Unable to load your firm workspaces.");
        const data: Firm[] = await response.json();
        setFirms(data);
        if (data.length === 0) setShowCreate(true);
      })
      .catch((cause) => {
        if (!controller.signal.aborted) setError(cause.message);
      });
    return () => controller.abort();
  }, []);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (step === 1) {
      setError("");
      setStep(2);
      return;
    }
    setBusy(true);
    setError("");
    try {
      const response = await fetch("/api/firm-workspaces", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          name: name.trim(),
          jurisdiction: jurisdiction.trim().toUpperCase(),
          timezone: timezone.trim(),
          locale: locale.trim(),
          currency: currency.trim().toUpperCase(),
          preview_acknowledgement: "terms-accepted-v1",
        }),
      });
      if (!response.ok) {
        const payload = await response.json().catch(() => null);
        throw new Error(typeof payload?.detail === "string" ? payload.detail : "Check the firm details and try again.");
      }
      const created: Firm = await response.json();
      setFirms((current) => [created, ...(current ?? [])]);
      router.push(`/workspaces/${created.organization_id}`);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Could not create the firm workspace.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="min-h-screen bg-slate-50 text-slate-900">
      <header className="border-b border-slate-200 bg-white">
        <div className="mx-auto flex max-w-4xl items-center justify-between px-6 py-4">
          <div className="flex items-center gap-3">
            <span className="text-base font-semibold tracking-tight text-slate-900">Counsel Standard</span>
            <span className="rounded-full bg-slate-100 px-2.5 py-0.5 text-xs font-medium text-slate-600">Workspaces</span>
          </div>
          <div className="flex items-center gap-3">
            <Link href="/workspaces/demo" className="text-xs font-medium text-slate-600 hover:text-slate-900 underline">
              Demo workspace
            </Link>
            <NeonSignOut />
          </div>
        </div>
      </header>

      <main className="mx-auto max-w-4xl space-y-8 px-6 py-10">
        {error && <p role="alert" className="rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">{error}</p>}
        {!firms && !error && <p role="status" className="text-sm text-slate-600">Loading your workspaces…</p>}

        {firms && firms.length > 0 && (
          <section className="space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div>
                <h1 className="text-2xl font-semibold tracking-tight text-slate-900">Your firm workspaces</h1>
                <p className="text-sm text-slate-600">Select a workspace to open its CRM, inbox, documents, and team controls.</p>
              </div>
              <Button type="button" onClick={() => { setShowCreate((open) => !open); setStep(1); setError(""); }}>
                {showCreate ? "Hide setup" : "New firm workspace"}
              </Button>
            </div>
            <div className="grid gap-4 sm:grid-cols-2">
              {firms.map((firm) => (
                <Link
                  key={firm.organization_id}
                  href={`/workspaces/${firm.organization_id}`}
                  className="group flex flex-col justify-between rounded-xl border border-slate-200 bg-white p-5 shadow-xs transition hover:border-slate-400"
                >
                  <div className="space-y-1.5">
                    <h2 className="text-lg font-semibold text-slate-900 group-hover:text-slate-700">{firm.name}</h2>
                    <p className="text-sm text-slate-600">
                      {firm.country ?? firm.jurisdiction ?? "—"} · {firm.currency ?? "—"} · {firm.timezone}
                    </p>
                  </div>
                  <span className="mt-4 inline-flex items-center text-sm font-medium text-slate-900">
                    Open workspace →
                  </span>
                </Link>
              ))}
            </div>
          </section>
        )}

        {firms && showCreate && (
          <section className="rounded-xl border border-slate-200 bg-white p-6 shadow-xs sm:p-8">
            <div className="mb-6 flex flex-wrap items-center justify-between gap-2 border-b border-slate-100 pb-4">
              <div>
                <p className="text-xs font-semibold uppercase tracking-wider text-slate-500">
                  Step {step} of 2 · Firm onboarding
                </p>
                <h2 className="mt-1 text-xl font-semibold text-slate-900">
                  {step === 1 ? "Set up your firm profile" : "Review and launch workspace"}
                </h2>
              </div>
              <div className="flex gap-1.5">
                <span className={`h-2 w-8 rounded-full ${step >= 1 ? "bg-slate-900" : "bg-slate-200"}`} />
                <span className={`h-2 w-8 rounded-full ${step === 2 ? "bg-slate-900" : "bg-slate-200"}`} />
              </div>
            </div>

            <form onSubmit={submit} className="space-y-4">
              {step === 1 ? (
                <>
                  <div className="field">
                    <label htmlFor="firm-name">Firm name</label>
                    <input
                      id="firm-name"
                      name="name"
                      placeholder="e.g. Sterling & Co. Solicitors"
                      required
                      maxLength={255}
                      value={name}
                      onChange={(e) => setName(e.target.value)}
                    />
                  </div>
                  <div className="grid gap-4 sm:grid-cols-2">
                    <div className="field">
                      <label htmlFor="firm-country">Country code (ISO-2)</label>
                      <input
                        id="firm-country"
                        name="jurisdiction"
                        placeholder="GB"
                        pattern="[A-Za-z]{2}"
                        required
                        value={jurisdiction}
                        onChange={(e) => setJurisdiction(e.target.value)}
                      />
                    </div>
                    <div className="field">
                      <label htmlFor="firm-currency">Currency code (ISO-3)</label>
                      <input
                        id="firm-currency"
                        name="currency"
                        placeholder="GBP"
                        pattern="[A-Za-z]{3}"
                        required
                        value={currency}
                        onChange={(e) => setCurrency(e.target.value)}
                      />
                    </div>
                    <div className="field">
                      <label htmlFor="firm-timezone">Time zone</label>
                      <input
                        id="firm-timezone"
                        name="timezone"
                        placeholder="Europe/London"
                        required
                        value={timezone}
                        onChange={(e) => setTimezone(e.target.value)}
                      />
                    </div>
                    <div className="field">
                      <label htmlFor="firm-locale">Locale</label>
                      <input
                        id="firm-locale"
                        name="locale"
                        placeholder="en-GB"
                        required
                        value={locale}
                        onChange={(e) => setLocale(e.target.value)}
                      />
                    </div>
                  </div>
                  <div className="pt-2">
                    <Button variant="primary" type="submit">Continue →</Button>
                  </div>
                </>
              ) : (
                <>
                  <dl className="grid gap-3 rounded-lg border border-slate-200 bg-slate-50 p-4 text-sm sm:grid-cols-2">
                    <div><dt className="text-slate-500">Firm name</dt><dd className="font-medium text-slate-900">{name}</dd></div>
                    <div><dt className="text-slate-500">Jurisdiction & currency</dt><dd className="font-medium text-slate-900">{jurisdiction.toUpperCase()} · {currency.toUpperCase()}</dd></div>
                    <div><dt className="text-slate-500">Time zone</dt><dd className="font-medium text-slate-900">{timezone}</dd></div>
                    <div><dt className="text-slate-500">Locale</dt><dd className="font-medium text-slate-900">{locale}</dd></div>
                  </dl>
                  <label className="flex items-start gap-2.5 py-2 text-sm text-slate-700">
                    <input
                      type="checkbox"
                      className="mt-0.5 h-4 w-4 w-auto min-h-0"
                      checked={acceptedTerms}
                      onChange={(e) => setAcceptedTerms(e.target.checked)}
                      required
                    />
                    <span>
                      I agree to the{" "}
                      <Link href="/terms-and-conditions" className="underline">Terms of Service</Link>{" "}
                      and{" "}
                      <Link href="/privacy-policy" className="underline">Privacy Policy</Link>{" "}
                      and confirm I am authorized to create this firm workspace.
                    </span>
                  </label>
                  <div className="flex flex-wrap gap-3 pt-2">
                    <Button type="button" onClick={() => setStep(1)} disabled={busy}>← Back</Button>
                    <Button variant="primary" type="submit" disabled={busy || !acceptedTerms}>
                      {busy ? "Creating workspace…" : "Launch workspace"}
                    </Button>
                  </div>
                </>
              )}
            </form>
          </section>
        )}
      </main>
    </div>
  );
}
