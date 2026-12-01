"use client";

import Link from "next/link";
import { StatCard } from "../../components/ui/stat-card";
import { Button } from "../../components/ui";
import { useWorkspace } from "./workspace-context";

export default function WorkspaceOverviewPage() {
  const { firmId, firm, overview, refreshOverview } = useWorkspace();
  const root = `/workspaces/${encodeURIComponent(firmId)}`;

  const stageCounts = overview?.enquiries_by_stage ?? {};
  const totalEnquiries = Object.values(stageCounts).reduce((sum, n) => sum + (n || 0), 0);
  const newCount = stageCounts.new ?? 0;
  const qualifiedCount = stageCounts.qualified ?? 0;
  const convertedCount = stageCounts.converted ?? 0;
  const closedCount = stageCounts.closed ?? 0;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-base font-semibold text-[#172334]">Practice pulse</h2>
          <p className="text-xs text-[#526174]">
            {overview?.generated_at
              ? `Last synchronized ${new Date(overview.generated_at).toLocaleString()}`
              : `Live metrics for ${firm?.name ?? "firm"}`}
          </p>
        </div>
        <div className="flex items-center gap-2">
          <Button type="button" onClick={() => void refreshOverview()}>
            Refresh metrics
          </Button>
          <Link
            href={`${root}/enquiries`}
            className="rounded-md bg-[#172334] px-3 py-2 text-xs font-semibold text-white hover:bg-slate-800"
          >
            Open CRM queue →
          </Link>
        </div>
      </div>

      {/* KPI Stat Cards — each linked to its filtered queue */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <StatCard
          title="New enquiries"
          value={newCount}
          subtitle={`${overview?.new_website_enquiries ?? 0} from website intake`}
          badge={{ text: "Intake", variant: "neutral" }}
          action={{ label: "Review new", href: `${root}/enquiries?queue=all` }}
        />
        <StatCard
          title="Needs attention"
          value={(overview?.unassigned_enquiries ?? 0) + (overview?.overdue_enquiries ?? 0)}
          subtitle={`${overview?.unassigned_enquiries ?? 0} unassigned · ${overview?.overdue_enquiries ?? 0} overdue`}
          badge={{
            text: (overview?.overdue_enquiries ?? 0) > 0 ? "Action due" : "On track",
            variant: (overview?.overdue_enquiries ?? 0) > 0 ? "error" : "positive",
          }}
          action={{ label: "Triage queue", href: `${root}/enquiries?queue=overdue` }}
        />
        <StatCard
          title="Matters"
          value={overview?.matters_by_status?.open ?? 0}
          subtitle={`${overview?.matters_by_status?.pending_review ?? 0} pending review`}
          badge={{
            text: (overview?.matters_by_status?.pending_review ?? 0) > 0 ? "Pending review" : "Active",
            variant: (overview?.matters_by_status?.pending_review ?? 0) > 0 ? "attention" : "positive",
          }}
          action={{ label: "View matters", href: `${root}/enquiries` }}
        />
        <StatCard
          title="WhatsApp inbox"
          value={overview?.unanswered_conversations ?? 0}
          subtitle={
            overview?.median_first_response_seconds != null
              ? `Median response ${Math.round(overview.median_first_response_seconds / 60)}m`
              : "Awaiting first response data"
          }
          badge={{
            text: (overview?.unanswered_conversations ?? 0) > 0 ? "Unanswered" : "Caught up",
            variant: (overview?.unanswered_conversations ?? 0) > 0 ? "attention" : "positive",
          }}
          action={{ label: "Open inbox", href: `${root}/inbox` }}
        />
      </div>

      {/* Intake Funnel */}
      <section className="rounded-lg border border-[#DCE2EA] bg-white p-5 shadow-xs space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <h3 className="text-sm font-semibold text-[#172334]">Intake & conversion funnel</h3>
            <p className="text-xs text-[#526174]">{totalEnquiries} total enquiries across all stages</p>
          </div>
          <Link href={`${root}/enquiries`} className="text-xs font-medium text-[#1648D8] hover:underline">
            Filter all enquiries →
          </Link>
        </div>

        <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
          {[
            { label: "New", count: newCount, color: "bg-[#1648D8]" },
            { label: "Qualified", count: qualifiedCount, color: "bg-amber-500" },
            { label: "Converted to Matter", count: convertedCount, color: "bg-emerald-600" },
            { label: "Closed", count: closedCount, color: "bg-slate-400" },
          ].map((stage) => {
            const pct = totalEnquiries > 0 ? Math.round((stage.count / totalEnquiries) * 100) : 0;
            return (
              <div key={stage.label} className="rounded border border-[#DCE2EA] bg-[#F8FAFC] p-3 space-y-2">
                <div className="flex items-baseline justify-between">
                  <span className="text-xs font-medium text-[#526174]">{stage.label}</span>
                  <span className="text-lg font-bold text-[#172334]">{stage.count}</span>
                </div>
                <div className="h-1.5 w-full rounded-full bg-slate-200 overflow-hidden">
                  <div className={`h-full ${stage.color}`} style={{ width: `${pct}%` }} />
                </div>
                <p className="text-[11px] text-[#526174]">{pct}% of total</p>
              </div>
            );
          })}
        </div>
      </section>

      {/* Provider Health & Job Backlog */}
      <div className="grid gap-4 sm:grid-cols-2">
        <section className="rounded-lg border border-[#DCE2EA] bg-white p-5 shadow-xs space-y-3">
          <div className="flex items-center justify-between">
            <h3 className="text-sm font-semibold text-[#172334]">Provider connections</h3>
            <Link href={`${root}/integrations`} className="text-xs font-medium text-[#1648D8] hover:underline">
              Manage integrations →
            </Link>
          </div>
          {overview?.provider_health && Object.keys(overview.provider_health).length > 0 ? (
            <ul className="divide-y divide-slate-100 text-sm">
              {Object.entries(overview.provider_health).map(([provider, info]) => (
                <li key={provider} className="flex items-center justify-between py-2">
                  <span className="capitalize font-medium text-[#172334]">{provider}</span>
                  <span className="rounded bg-slate-100 px-2 py-0.5 text-xs font-medium text-[#526174]">
                    {info.status}
                  </span>
                </li>
              ))}
            </ul>
          ) : (
            <p className="text-xs text-[#526174]">
              No external providers connected yet. Connect WhatsApp, Asana, or SharePoint in Integrations.
            </p>
          )}
        </section>

        <section className="rounded-lg border border-[#DCE2EA] bg-white p-5 shadow-xs space-y-3">
          <div className="flex items-center justify-between">
            <h3 className="text-sm font-semibold text-[#172334]">Background job queue</h3>
            <Link href={`${root}/operations`} className="text-xs font-medium text-[#1648D8] hover:underline">
              Open operations →
            </Link>
          </div>
          {overview?.job_backlog && Object.keys(overview.job_backlog).length > 0 ? (
            <ul className="divide-y divide-slate-100 text-sm">
              {Object.entries(overview.job_backlog).map(([status, count]) => (
                <li key={status} className="flex items-center justify-between py-2">
                  <span className="capitalize text-[#526174]">{status.replace("_", " ")}</span>
                  <span className="font-semibold text-[#172334]">{count}</span>
                </li>
              ))}
            </ul>
          ) : (
            <p className="text-xs text-[#526174]">Queue is clear. Failed or dead-lettered jobs appear here for replay.</p>
          )}
        </section>
      </div>
    </div>
  );
}
