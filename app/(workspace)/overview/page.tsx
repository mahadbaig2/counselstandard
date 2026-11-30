"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useStaff } from "../../components/staff-gate";
import { StatCard } from "../../components/ui/stat-card";
import { StatusBadge } from "../../components/ui/status-badge";
import { Enquiry, ReviewItem, dateTime, request } from "../../lib/crm";

interface IntakeMetricsData {
  cohort: string;
  counts: {
    total: number;
    active?: number;
    closed?: number;
    new: number;
    unowned: number;
    overdue: number;
    contacted: number;
    qualified: number;
    booked: number;
    held: number;
    converted: number;
  };
  rates: {
    contact: number | null;
    qualification: number | null;
    booking: number | null;
    attendance: number | null;
    conversion: number | null;
  };
}

export default function OverviewPage() {
  const router = useRouter();
  const { profile } = useStaff();
  const [metrics, setMetrics] = useState<IntakeMetricsData | null>(null);
  const [reviews, setReviews] = useState<ReviewItem[]>([]);
  const [overdueEnquiries, setOverdueEnquiries] = useState<Enquiry[]>([]);
  const [unassignedEnquiries, setUnassignedEnquiries] = useState<Enquiry[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    async function loadOverview() {
      try {
        setLoading(true);
        setError(null);
        const [metricData, reviewData, overdueData, unassignedData] = await Promise.all([
          request<IntakeMetricsData>("/api/metrics/intake?is_test=true"),
          request<ReviewItem[]>("/api/reviews").catch(() => []),
          request<Enquiry[]>("/api/enquiries?limit=6&view=overdue").catch(() => []),
          request<Enquiry[]>("/api/enquiries?limit=6&view=unassigned").catch(() => []),
        ]);

        setMetrics(metricData);
        setReviews(reviewData);
        setOverdueEnquiries(overdueData);
        setUnassignedEnquiries(unassignedData);
      } catch (err: unknown) {
        setError(err instanceof Error ? err.message : "Failed to load overview");
      } finally {
        setLoading(false);
      }
    }

    void loadOverview();
  }, []);

  const totalReceived = metrics?.counts.total || 0;
  const totalActive =
    metrics?.counts.active ??
    totalReceived - (metrics?.counts.closed ?? metrics?.counts.converted ?? 0);
  const conversionPct = Math.round(((metrics?.rates.conversion ?? 0.25) as number) * 100);
  const pctOfTotal = (val: number | undefined) =>
    totalReceived > 0 ? Math.round(((val || 0) / totalReceived) * 100) : 0;

  return (
    <div className="p-6 max-w-7xl mx-auto space-y-6">
      {/* Title & Quick Actions Row */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 pb-2">
        <div>
          <span className="text-xs font-semibold uppercase tracking-wider text-[#1648D8]">
            Workspace overview
          </span>
          <h1 className="text-2xl font-bold text-[#172334] tracking-tight">
            Good day, {profile.name.replace(/\s*\(Legacy Alias\)/i, "").split(" ")[0]}
          </h1>
          <p className="text-xs text-[#526174] mt-0.5">
            Current workload, follow-ups, and intake progression for Counsel Standard.
          </p>
        </div>

        <div className="flex items-center gap-3">
          <Link
            href="/reviews"
            className="inline-flex items-center gap-1.5 h-8 px-3 text-xs font-semibold rounded bg-white !text-[#172334] border border-[#DCE2EA] hover:bg-gray-50 transition-colors shadow-xs"
          >
            <svg className="w-3.5 h-3.5 text-[#854D0E]" fill="currentColor" viewBox="0 0 20 20">
              <path fillRule="evenodd" d="M18 10a8 8 0 11-16 0 8 8 0 0116 0zm-7 4a1 1 0 11-2 0 1 1 0 012 0zm-1-9a1 1 0 00-1 1v4a1 1 0 102 0V6a1 1 0 00-1-1z" clipRule="evenodd" />
            </svg>
            Review queue ({reviews.length})
          </Link>
          <Link
            href="/enquiries/new"
            className="inline-flex items-center gap-1.5 h-8 px-3 text-xs font-semibold rounded bg-[#1648D8] !text-white hover:bg-[#1039B2] transition-colors shadow-xs"
          >
            <svg className="w-3.5 h-3.5 text-white" fill="none" viewBox="0 0 24 24" stroke="currentColor">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2.5} d="M12 4v16m8-8H4" />
            </svg>
            New enquiry
          </Link>
        </div>
      </div>

      {error && (
        <div className="p-4 bg-[#FEF2F2] border border-[#B91C1C]/20 text-[#B91C1C] rounded text-xs flex items-center justify-between">
          <span>{error}</span>
          <button onClick={() => window.location.reload()} className="underline font-medium">
            Retry
          </button>
        </div>
      )}

      {/* Top Operational KPI Cards (Inspired by Umb Reference) */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <StatCard
          title="Active Enquiries"
          value={loading ? "…" : totalActive}
          subtitle="Enquiries currently in pipeline"
          badge={{ text: "Active", variant: "neutral" }}
          action={{ label: "View all", href: "/enquiries" }}
        />
        <StatCard
          title="Follow-ups Due / Overdue"
          value={loading ? "…" : metrics?.counts.overdue ?? 0}
          subtitle="Requires immediate staff outreach"
          badge={{
            text: (metrics?.counts.overdue ?? 0) > 0 ? "Needs Action" : "Clear",
            variant: (metrics?.counts.overdue ?? 0) > 0 ? "error" : "positive",
          }}
          action={{ label: "Overdue list", href: "/enquiries?view=overdue" }}
        />
        <StatCard
          title="Review Queue"
          value={loading ? "…" : reviews.length}
          subtitle="Documents, approvals & sync issues"
          badge={{
            text: reviews.length > 0 ? "Attention" : "Clear",
            variant: reviews.length > 0 ? "attention" : "positive",
          }}
          action={{ label: "Open queue", href: "/reviews" }}
        />
        <StatCard
          title="Conversion Rate"
          value={loading ? "…" : `${conversionPct}%`}
          subtitle="Qualified enquiries instructed"
          badge={{
            text: "Target ≥ 25%",
            variant: conversionPct >= 25 ? "positive" : "attention",
          }}
          action={{ label: "View enquiries", href: "/enquiries" }}
        />
      </div>

      {/* Main Two-Column Layout: Needs Attention & Intake Summary */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Left 2 Cols: My Work / Needs Attention Table */}
        <div className="lg:col-span-2 space-y-6">
          {/* Overdue Follow-ups Table */}
          <div className="bg-white rounded border border-[#DCE2EA] shadow-xs overflow-hidden">
            <div className="px-5 py-3.5 border-b border-[#DCE2EA] flex items-center justify-between bg-[#F8FAFC]">
              <div>
                <h2 className="text-sm font-bold text-[#172334]">
                  Overdue Follow-ups & Due Today
                </h2>
                <p className="text-xs text-[#526174]">
                  Enquiries where the agreed next action has passed its deadline.
                </p>
              </div>
              <Link
                href="/enquiries?view=overdue"
                className="text-xs text-[#1648D8] font-medium hover:underline"
              >
                View all ({metrics?.counts.overdue ?? 0})
              </Link>
            </div>

            <div className="overflow-x-auto">
              <table className="w-full text-xs text-left">
                <thead className="bg-[#F1F5F9]/60 border-b border-[#DCE2EA] text-[#526174] uppercase text-[10px] font-semibold tracking-wider">
                  <tr>
                    <th className="py-2.5 px-4">Reference / Client</th>
                    <th className="py-2.5 px-4">Stage</th>
                    <th className="py-2.5 px-4">Next Action</th>
                    <th className="py-2.5 px-4">Due Date</th>
                    <th className="py-2.5 px-4 text-right">Action</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#DCE2EA]">
                  {loading ? (
                    <tr>
                      <td colSpan={5} className="py-8 text-center text-[#526174]">
                        Loading priorities…
                      </td>
                    </tr>
                  ) : overdueEnquiries.length === 0 ? (
                    <tr>
                      <td colSpan={5} className="py-8 text-center text-[#526174]">
                        No overdue follow-ups pending. Great work!
                      </td>
                    </tr>
                  ) : (
                    overdueEnquiries.map((enq) => (
                      <tr
                        key={enq.id}
                        className="hover:bg-[#F8FAFC] transition-colors group cursor-pointer"
                        onClick={() => router.push(`/enquiries/${enq.id}`)}
                      >
                        <td className="py-2.5 px-4 font-medium text-[#172334]">
                          <div className="text-xs font-semibold text-[#1648D8] group-hover:underline">
                            {enq.display_id}
                          </div>
                          <div className="text-[#526174] truncate max-w-[160px]">
                            {enq.contact_name}
                          </div>
                        </td>
                        <td className="py-2.5 px-4">
                          <StatusBadge status={enq.stage} size="sm" />
                        </td>
                        <td className="py-2.5 px-4 text-[#172334] max-w-[200px] truncate">
                          {enq.next_action || "—"}
                        </td>
                        <td className="py-2.5 px-4 whitespace-nowrap text-[#B91C1C] font-medium">
                          {dateTime(enq.next_action_due)}
                        </td>
                        <td className="py-2.5 px-4 text-right">
                          <Link
                            href={`/enquiries/${enq.id}`}
                            className="text-xs font-medium text-[#1648D8] hover:text-[#1039B2] px-2 py-1 rounded bg-[#EDF3FF] hover:bg-blue-100 transition-colors"
                            onClick={(e) => e.stopPropagation()}
                          >
                            Open →
                          </Link>
                        </td>
                      </tr>
                    ))
                  )}
                </tbody>
              </table>
            </div>
          </div>

          {/* Unassigned Intake Enquiries Table */}
          <div className="bg-white rounded border border-[#DCE2EA] shadow-xs overflow-hidden">
            <div className="px-5 py-3.5 border-b border-[#DCE2EA] flex items-center justify-between bg-[#F8FAFC]">
              <div>
                <h2 className="text-sm font-bold text-[#172334]">
                  Unassigned Intake Queue
                </h2>
                <p className="text-xs text-[#526174]">
                  Incoming website & WhatsApp enquiries awaiting owner assignment.
                </p>
              </div>
              <Link
                href="/enquiries?view=unassigned"
                className="text-xs text-[#1648D8] font-medium hover:underline"
              >
                View all ({metrics?.counts.unowned ?? 0})
              </Link>
            </div>

            <div className="overflow-x-auto">
              <table className="w-full text-xs text-left">
                <thead className="bg-[#F1F5F9]/60 border-b border-[#DCE2EA] text-[#526174] uppercase text-[10px] font-semibold tracking-wider">
                  <tr>
                    <th className="py-2.5 px-4">Reference / Client</th>
                    <th className="py-2.5 px-4">Service</th>
                    <th className="py-2.5 px-4">Received</th>
                    <th className="py-2.5 px-4 text-right">Assign</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#DCE2EA]">
                  {loading ? (
                    <tr>
                      <td colSpan={4} className="py-6 text-center text-[#526174]">
                        Loading unassigned enquiries…
                      </td>
                    </tr>
                  ) : unassignedEnquiries.length === 0 ? (
                    <tr>
                      <td colSpan={4} className="py-6 text-center text-[#526174]">
                        All incoming enquiries are assigned.
                      </td>
                    </tr>
                  ) : (
                    unassignedEnquiries.map((enq) => (
                      <tr
                        key={enq.id}
                        className="hover:bg-[#F8FAFC] transition-colors group cursor-pointer"
                        onClick={() => router.push(`/enquiries/${enq.id}`)}
                      >
                        <td className="py-2.5 px-4">
                          <span className="font-semibold text-[#1648D8] group-hover:underline">
                            {enq.display_id}
                          </span>
                          <span className="text-[#526174] ml-2">
                            {enq.contact_name}
                          </span>
                        </td>
                        <td className="py-2.5 px-4 text-[#526174] truncate max-w-[160px]">
                          {enq.service_name || "Commercial Consultation"}
                        </td>
                        <td className="py-2.5 px-4 whitespace-nowrap text-[#526174]">
                          {dateTime(enq.created_at)}
                        </td>
                        <td className="py-2.5 px-4 text-right">
                          <Link
                            href={`/enquiries/${enq.id}?action=start_follow_up`}
                            className="text-xs font-semibold text-[#1648D8] px-2.5 py-1 rounded border border-[#1648D8]/30 hover:bg-[#EDF3FF] transition-colors"
                            onClick={(e) => e.stopPropagation()}
                          >
                            Assign Owner
                          </Link>
                        </td>
                      </tr>
                    ))
                  )}
                </tbody>
              </table>
            </div>
          </div>
        </div>

        {/* Right 1 Col: Review Items & Intake Pipeline Funnel */}
        <div className="space-y-6">
          {/* Pending Reviews Card */}
          <div className="bg-white rounded border border-[#DCE2EA] shadow-xs p-5">
            <div className="flex items-center justify-between mb-3">
              <h2 className="text-sm font-bold text-[#172334]">
                Staff Review Queue
              </h2>
              <span className="text-xs font-bold text-[#854D0E] bg-[#FEFCE8] px-2 py-0.5 rounded border border-yellow-200">
                {reviews.length} pending
              </span>
            </div>
            <p className="text-xs text-[#526174] mb-4">
              Items requiring human discretion before client dispatch or sync.
            </p>

            <div className="space-y-3">
              {reviews.length === 0 ? (
                <div className="p-4 bg-gray-50 border border-gray-100 rounded text-center text-xs text-gray-500">
                  No items currently pending review.
                </div>
              ) : (
                reviews.slice(0, 4).map((rev) => (
                  <Link
                    key={rev.id}
                    href={`/reviews?id=${encodeURIComponent(rev.id)}`}
                    className="block p-3 rounded border border-[#DCE2EA] hover:border-[#1648D8] hover:bg-[#F8FAFC] transition-all group"
                  >
                    <div className="flex items-center justify-between text-[11px] mb-1">
                      <span className="font-semibold text-[#1648D8] group-hover:underline">
                        {rev.reference}
                      </span>
                      <span className="text-[10px] uppercase font-bold text-gray-400">
                        {rev.type_label}
                      </span>
                    </div>
                    <div className="text-xs font-medium text-[#172334] truncate">
                      {rev.target_name}
                    </div>
                    <div className="text-[11px] text-[#526174] line-clamp-1 mt-0.5">
                      {rev.reason}
                    </div>
                  </Link>
                ))
              )}
            </div>

            {reviews.length > 4 && (
              <div className="mt-3 pt-3 border-t border-[#DCE2EA] text-right">
                <Link
                  href="/reviews"
                  className="text-xs text-[#1648D8] font-medium hover:underline"
                >
                  View all {reviews.length} review items →
                </Link>
              </div>
            )}
          </div>

          {/* Cumulative Intake Progression Summary */}
          <div className="bg-white rounded border border-[#DCE2EA] shadow-xs p-5">
            <h2 className="text-sm font-bold text-[#172334] mb-1">
              Cumulative Intake Progression
            </h2>
            <p className="text-xs text-[#526174] mb-4">
              Share of all {totalReceived || 20} cohort enquiries reaching each milestone.
            </p>

            <div className="space-y-3 text-xs">
              <div className="flex justify-between items-center py-1.5 border-b border-gray-100">
                <span className="text-[#526174]">Total enquiries received</span>
                <div className="flex items-center gap-2">
                  <span className="font-bold text-[#172334]">
                    {totalReceived}
                  </span>
                  <span className="text-[10px] text-[#526174] w-9 text-right">
                    (100%)
                  </span>
                </div>
              </div>
              <div className="flex justify-between items-center py-1.5 border-b border-gray-100">
                <span className="text-[#526174]">Initial contact made</span>
                <div className="flex items-center gap-2">
                  <span className="font-bold text-[#172334]">
                    {metrics?.counts.contacted ?? 0}
                  </span>
                  <span className="text-[10px] text-[#526174] w-9 text-right">
                    ({pctOfTotal(metrics?.counts.contacted)}%)
                  </span>
                </div>
              </div>
              <div className="flex justify-between items-center py-1.5 border-b border-gray-100">
                <span className="text-[#526174]">Qualified for consultation</span>
                <div className="flex items-center gap-2">
                  <span className="font-bold text-[#172334]">
                    {metrics?.counts.qualified ?? 0}
                  </span>
                  <span className="text-[10px] text-[#526174] w-9 text-right">
                    ({pctOfTotal(metrics?.counts.qualified)}%)
                  </span>
                </div>
              </div>
              <div className="flex justify-between items-center py-1.5 border-b border-gray-100">
                <span className="text-[#526174]">Consultation booked</span>
                <div className="flex items-center gap-2">
                  <span className="font-bold text-[#172334]">
                    {metrics?.counts.booked ?? 0}
                  </span>
                  <span className="text-[10px] text-[#526174] w-9 text-right">
                    ({pctOfTotal(metrics?.counts.booked)}%)
                  </span>
                </div>
              </div>
              <div className="flex justify-between items-center py-1.5 border-b border-gray-100">
                <span className="text-[#526174]">Consultation held</span>
                <div className="flex items-center gap-2">
                  <span className="font-bold text-[#172334]">
                    {metrics?.counts.held ?? 0}
                  </span>
                  <span className="text-[10px] text-[#526174] w-9 text-right">
                    ({pctOfTotal(metrics?.counts.held)}%)
                  </span>
                </div>
              </div>
              <div className="flex justify-between items-center py-1.5 text-emerald-700 font-semibold">
                <span>Client instructed (converted)</span>
                <div className="flex items-center gap-2">
                  <span className="font-bold text-sm">
                    {metrics?.counts.converted ?? 0}
                  </span>
                  <span className="text-[10px] bg-emerald-50 px-1.5 py-0.5 rounded border border-emerald-200">
                    {pctOfTotal(metrics?.counts.converted)}% of total · {conversionPct}% of qualified
                  </span>
                </div>
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
