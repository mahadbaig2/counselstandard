"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import { NeonSignOut } from "../../components/neon-account-form";
import { Button } from "../../components/ui";
import { FirmBilling } from "./firm-billing";
import { FirmCrm } from "./firm-crm";
import { FirmInbox } from "./firm-inbox";
import { FirmIntegrations } from "./firm-integrations";
import { FirmKnowledge } from "./firm-knowledge";
import { FirmOperations } from "./firm-operations";
import { FirmSettingsPanel } from "./firm-settings";
import { FirmTeam } from "./firm-team";
import { FirmWebsiteIntake } from "./firm-website-intake";

type Firm = {
  name: string;
  jurisdiction: string | null;
  country?: string | null;
  timezone: string;
  locale: string;
  currency: string | null;
};

type OverviewMetrics = {
  enquiries_by_stage: Record<string, number>;
  new_website_enquiries: number;
  unassigned_enquiries: number;
  overdue_enquiries: number;
  matters_by_status: Record<string, number>;
  median_first_response_seconds?: number | null;
  unanswered_conversations?: number;
  provider_health?: Record<string, { status: string; last_error?: string | null }>;
  job_backlog?: Record<string, number>;
  generated_at: string;
};

type NavTab =
  | "overview"
  | "crm"
  | "inbox"
  | "knowledge"
  | "intake"
  | "integrations"
  | "operations"
  | "team"
  | "billing"
  | "settings";

const NAV_ITEMS: { id: NavTab; label: string; group: "Workspace" | "Channels & AI" | "Administration" }[] = [
  { id: "overview", label: "Overview", group: "Workspace" },
  { id: "crm", label: "CRM & Matters", group: "Workspace" },
  { id: "inbox", label: "WhatsApp Inbox", group: "Workspace" },
  { id: "knowledge", label: "Knowledge & AI", group: "Channels & AI" },
  { id: "intake", label: "Website Intake", group: "Channels & AI" },
  { id: "integrations", label: "Integrations", group: "Channels & AI" },
  { id: "operations", label: "Operations & Data", group: "Administration" },
  { id: "team", label: "Team & Roles", group: "Administration" },
  { id: "billing", label: "Billing & Support", group: "Administration" },
  { id: "settings", label: "Settings", group: "Administration" },
];

export function FirmWorkspace({ firmId }: { firmId: string }) {
  const [firm, setFirm] = useState<Firm | null>(null);
  const [overview, setOverview] = useState<OverviewMetrics | null>(null);
  const [activeTab, setActiveTab] = useState<NavTab>("overview");
  const [error, setError] = useState("");

  const loadOverview = useCallback(async (signal?: AbortSignal) => {
    try {
      const res = await fetch(`/api/firm-workspaces/${encodeURIComponent(firmId)}/overview`, {
        cache: "no-store",
        signal,
      });
      if (res.ok) setOverview(await res.json());
    } catch {
      // Overview metrics are non-blocking for workspace shell
    }
  }, [firmId]);

  useEffect(() => {
    const controller = new AbortController();
    fetch(`/api/firm-workspaces/${encodeURIComponent(firmId)}`, { cache: "no-store", signal: controller.signal })
      .then(async (response) => {
        if (!response.ok) throw new Error(response.status === 404 ? "Firm not found." : "Unable to load this firm.");
        setFirm(await response.json());
        void loadOverview(controller.signal);
      })
      .catch((cause) => {
        if (!controller.signal.aborted) setError(cause.message);
      });
    return () => controller.abort();
  }, [firmId, loadOverview]);

  const activeItem = NAV_ITEMS.find((item) => item.id === activeTab) ?? NAV_ITEMS[0];
  const groups: ("Workspace" | "Channels & AI" | "Administration")[] = ["Workspace", "Channels & AI", "Administration"];

  return (
    <div className="min-h-screen bg-slate-50 text-slate-900 flex flex-col lg:flex-row">
      <aside className="border-b border-slate-200 bg-white lg:w-64 lg:shrink-0 lg:border-b-0 lg:border-r flex flex-col justify-between">
        <div className="p-5 space-y-6">
          <div className="space-y-1">
            <Link href="/workspaces" className="text-xs font-medium text-slate-500 hover:text-slate-900">
              ← All workspaces
            </Link>
            <div className="pt-1">
              <p className="text-xs font-semibold uppercase tracking-wider text-slate-400">Counsel Standard</p>
              <h1 className="truncate text-base font-semibold text-slate-900">{firm?.name ?? "Loading firm…"}</h1>
            </div>
          </div>

          <nav aria-label="Workspace sections" className="space-y-5">
            {groups.map((group) => (
              <div key={group} className="space-y-1">
                <p className="px-2.5 text-[11px] font-semibold uppercase tracking-wider text-slate-400">{group}</p>
                <div className="flex flex-row flex-wrap gap-1 lg:flex-col">
                  {NAV_ITEMS.filter((item) => item.group === group).map((item) => {
                    const selected = activeTab === item.id;
                    return (
                      <button
                        key={item.id}
                        type="button"
                        onClick={() => setActiveTab(item.id)}
                        aria-current={selected ? "page" : undefined}
                        className={`rounded-lg px-3 py-2 text-left text-sm font-medium transition ${
                          selected
                            ? "bg-slate-900 text-white"
                            : "text-slate-600 hover:bg-slate-100 hover:text-slate-900"
                        }`}
                      >
                        {item.label}
                      </button>
                    );
                  })}
                </div>
              </div>
            ))}
          </nav>
        </div>

        <div className="hidden lg:block border-t border-slate-200 p-4">
          <NeonSignOut />
        </div>
      </aside>

      <div className="flex-1 min-w-0 flex flex-col">
        <header className="sticky top-0 z-10 border-b border-slate-200 bg-white/95 backdrop-blur px-6 py-4">
          <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-3">
            <div>
              <h2 className="text-lg font-semibold text-slate-900">{activeItem.label}</h2>
              {firm && (
                <p className="text-xs text-slate-500">
                  {firm.country ?? firm.jurisdiction ?? "—"} · {firm.currency ?? "—"} · {firm.timezone} · {firm.locale}
                </p>
              )}
            </div>
            <div className="flex items-center gap-3 lg:hidden">
              <NeonSignOut />
            </div>
          </div>
        </header>

        <main className="mx-auto w-full max-w-6xl flex-1 space-y-6 p-6">
          {error && <p role="alert" className="rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">{error}</p>}
          {!firm && !error && <p role="status" className="text-sm text-slate-600">Loading workspace…</p>}

          {firm && activeTab === "overview" && (
            <div className="space-y-6">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <div>
                  <h3 className="text-base font-semibold text-slate-900">Practice pulse</h3>
                  <p className="text-sm text-slate-600">Live enquiry, matter, inbox, and background job metrics for {firm.name}.</p>
                </div>
                <Button type="button" onClick={() => void loadOverview()}>Refresh metrics</Button>
              </div>

              {overview && (
                <>
                  <dl className="grid grid-cols-2 gap-4 sm:grid-cols-4">
                    <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-xs">
                      <dt className="text-xs font-medium text-slate-500">New enquiries</dt>
                      <dd className="mt-1 text-2xl font-semibold text-slate-900">{overview.enquiries_by_stage?.new ?? 0}</dd>
                    </div>
                    <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-xs">
                      <dt className="text-xs font-medium text-slate-500">Website intake</dt>
                      <dd className="mt-1 text-2xl font-semibold text-slate-900">{overview.new_website_enquiries ?? 0}</dd>
                    </div>
                    <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-xs">
                      <dt className="text-xs font-medium text-slate-500">Unassigned</dt>
                      <dd className="mt-1 text-2xl font-semibold text-slate-900">{overview.unassigned_enquiries ?? 0}</dd>
                    </div>
                    <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-xs">
                      <dt className="text-xs font-medium text-slate-500">Overdue</dt>
                      <dd className="mt-1 text-2xl font-semibold text-slate-900">{overview.overdue_enquiries ?? 0}</dd>
                    </div>
                    <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-xs">
                      <dt className="text-xs font-medium text-slate-500">Matters pending review</dt>
                      <dd className="mt-1 text-2xl font-semibold text-slate-900">{overview.matters_by_status?.pending_review ?? 0}</dd>
                    </div>
                    <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-xs">
                      <dt className="text-xs font-medium text-slate-500">Open matters</dt>
                      <dd className="mt-1 text-2xl font-semibold text-slate-900">{overview.matters_by_status?.open ?? 0}</dd>
                    </div>
                    <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-xs">
                      <dt className="text-xs font-medium text-slate-500">Unanswered WhatsApp</dt>
                      <dd className="mt-1 text-2xl font-semibold text-slate-900">{overview.unanswered_conversations ?? 0}</dd>
                    </div>
                    <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-xs">
                      <dt className="text-xs font-medium text-slate-500">Median first response</dt>
                      <dd className="mt-1 text-2xl font-semibold text-slate-900">
                        {overview.median_first_response_seconds != null
                          ? `${Math.round(overview.median_first_response_seconds / 60)}m`
                          : "—"}
                      </dd>
                    </div>
                  </dl>

                  <div className="grid gap-4 sm:grid-cols-2">
                    <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs space-y-3">
                      <div className="flex items-center justify-between">
                        <h4 className="text-sm font-semibold text-slate-900">Provider connections</h4>
                        <button type="button" onClick={() => setActiveTab("integrations")} className="text-xs font-medium text-slate-600 hover:text-slate-900 underline">
                          Manage
                        </button>
                      </div>
                      {overview.provider_health && Object.keys(overview.provider_health).length > 0 ? (
                        <ul className="space-y-2 text-sm">
                          {Object.entries(overview.provider_health).map(([provider, info]) => (
                            <li key={provider} className="flex items-center justify-between border-t border-slate-100 pt-2">
                              <span className="capitalize font-medium text-slate-800">{provider}</span>
                              <span className="rounded-full bg-slate-100 px-2.5 py-0.5 text-xs text-slate-700">{info.status}</span>
                            </li>
                          ))}
                        </ul>
                      ) : (
                        <p className="text-sm text-slate-500">No providers connected yet.</p>
                      )}
                    </section>

                    <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs space-y-3">
                      <div className="flex items-center justify-between">
                        <h4 className="text-sm font-semibold text-slate-900">Background job queue</h4>
                        <button type="button" onClick={() => setActiveTab("operations")} className="text-xs font-medium text-slate-600 hover:text-slate-900 underline">
                          Inspect queue
                        </button>
                      </div>
                      {overview.job_backlog && Object.keys(overview.job_backlog).length > 0 ? (
                        <ul className="space-y-2 text-sm">
                          {Object.entries(overview.job_backlog).map(([status, count]) => (
                            <li key={status} className="flex items-center justify-between border-t border-slate-100 pt-2">
                              <span className="capitalize text-slate-700">{status.replace("_", " ")}</span>
                              <span className="font-semibold text-slate-900">{count}</span>
                            </li>
                          ))}
                        </ul>
                      ) : (
                        <p className="text-sm text-slate-500">Queue is clear.</p>
                      )}
                    </section>
                  </div>
                </>
              )}

              <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs space-y-3">
                <h4 className="text-sm font-semibold text-slate-900">Quick actions</h4>
                <div className="flex flex-wrap gap-2">
                  <Button type="button" onClick={() => setActiveTab("crm")}>Open CRM & Matters</Button>
                  <Button type="button" onClick={() => setActiveTab("inbox")}>Open WhatsApp Inbox</Button>
                  <Button type="button" onClick={() => setActiveTab("knowledge")}>Knowledge & AI</Button>
                  <Button type="button" onClick={() => setActiveTab("intake")}>Website Intake Token</Button>
                  <Button type="button" onClick={() => setActiveTab("team")}>Invite Team</Button>
                </div>
              </section>
            </div>
          )}

          {firm && activeTab === "crm" && <FirmCrm key={firmId} firmId={firmId} />}
          {firm && activeTab === "inbox" && <FirmInbox key={`inbox-${firmId}`} firmId={firmId} />}
          {firm && activeTab === "knowledge" && <FirmKnowledge key={firmId} firmId={firmId} />}
          {firm && activeTab === "intake" && <FirmWebsiteIntake key={firmId} firmId={firmId} />}
          {firm && activeTab === "integrations" && <FirmIntegrations key={`int-${firmId}`} firmId={firmId} />}
          {firm && activeTab === "operations" && <FirmOperations key={`ops-${firmId}`} firmId={firmId} />}
          {firm && activeTab === "team" && <FirmTeam key={firmId} firmId={firmId} />}
          {firm && activeTab === "billing" && <FirmBilling key={`billing-${firmId}`} firmId={firmId} />}
          {firm && activeTab === "settings" && <FirmSettingsPanel key={`settings-${firmId}`} firmId={firmId} onFirmUpdated={setFirm} />}
        </main>
      </div>
    </div>
  );
}
