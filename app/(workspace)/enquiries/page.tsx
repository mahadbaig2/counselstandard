"use client";

import { useEffect, useState, useCallback, Suspense } from "react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { StatusBadge } from "../../components/ui/status-badge";
import { useStaff } from "../../components/staff-gate";
import {
  Enquiry,
  Service,
  StaffUser,
  dateTime,
  dateOnly,
  canonicalStages,
  stageLabels,
  request,
} from "../../lib/crm";

export default function EnquiriesPage() {
  return (
    <Suspense fallback={<div className="p-8 text-center text-xs text-gray-500">Loading enquiries…</div>}>
      <EnquiriesContent />
    </Suspense>
  );
}

function EnquiriesContent() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const { profile } = useStaff();

  // Query params
  const currentView = searchParams.get("view") || "all";
  const search = searchParams.get("search") || "";
  const stage = searchParams.get("stage") || "";
  const owner = searchParams.get("owner") || "";
  const service = searchParams.get("service") || "";
  const page = parseInt(searchParams.get("page") || "0", 10);
  const limit = 25;

  // Data states
  const [enquiries, setEnquiries] = useState<Enquiry[]>([]);
  const [totalCount, setTotalCount] = useState<number>(0);
  const [services, setServices] = useState<Service[]>([]);
  const [users, setUsers] = useState<StaffUser[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  // Search input state
  const [searchInput, setSearchInput] = useState(search);

  // Load services and users on mount
  useEffect(() => {
    Promise.all([
      request<Service[]>("/api/services").catch(() => []),
      request<StaffUser[]>("/api/users").catch(() => []),
    ]).then(([srvs, usrs]) => {
      setServices(srvs);
      setUsers(usrs);
    });
  }, []);

  // Update query params helper
  const updateParams = useCallback(
    (newParams: Record<string, string | number | null>) => {
      const params = new URLSearchParams(searchParams.toString());
      Object.entries(newParams).forEach(([k, v]) => {
        if (v === null || v === "" || (k === "page" && v === 0) || (k === "view" && v === "all")) {
          params.delete(k);
        } else {
          params.set(k, String(v));
        }
      });
      router.push(`/enquiries?${params.toString()}`);
    },
    [router, searchParams]
  );

  // Fetch enquiries with X-Total-Count
  useEffect(() => {
    let active = true;
    async function fetchEnquiries() {
      setLoading(true);
      setError(null);
      try {
        const queryObj = new URLSearchParams();
        queryObj.set("limit", String(limit));
        queryObj.set("offset", String(page * limit));
        if (search) queryObj.set("search", search);
        if (stage) queryObj.set("stage", stage);
        if (owner) queryObj.set("owner_id", owner);
        if (service) queryObj.set("service_code", service);
        if (currentView && currentView !== "all") queryObj.set("view", currentView);

        // Fetch with raw response to read X-Total-Count header
        const res = await fetch(`/api/enquiries?${queryObj.toString()}`, {
          cache: "no-store",
          headers: {
            "X-User-Id": profile.id,
          },
        });

        if (!res.ok) throw new Error("Failed to load enquiries list.");

        const countHeader = res.headers.get("X-Total-Count");
        const count = countHeader ? parseInt(countHeader, 10) : 0;
        const items = await res.json();

        if (active) {
          setEnquiries(items);
          setTotalCount(count || items.length);
        }
      } catch (err: unknown) {
        if (active) {
          setError(err instanceof Error ? err.message : "Failed to load enquiries.");
        }
      } finally {
        if (active) setLoading(false);
      }
    }

    void fetchEnquiries();
    return () => {
      active = false;
    };
  }, [currentView, search, stage, owner, service, page, profile.id]);

  function handleSearchSubmit(e: React.FormEvent) {
    e.preventDefault();
    updateParams({ search: searchInput.trim(), page: 0 });
  }

  function clearFilters() {
    setSearchInput("");
    router.push("/enquiries");
  }

  const savedViews = [
    { id: "all", label: "All Enquiries" },
    { id: "mine", label: "Assigned to Me" },
    { id: "unassigned", label: "Unassigned" },
    { id: "overdue", label: "Overdue Follow-ups" },
    { id: "needs_review", label: "Needs Review" },
  ];

  const totalPages = Math.ceil(totalCount / limit);
  const hasActiveFilters = Boolean(search || stage || owner || service || currentView !== "all");

  return (
    <div className="p-6 max-w-7xl mx-auto space-y-4">
      {/* Page Title & Actions */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <span className="text-xs font-semibold uppercase tracking-wider text-[#1648D8]">
            Records Management
          </span>
          <h1 className="text-2xl font-bold text-[#172334] tracking-tight">
            Enquiries Register
          </h1>
          <p className="text-xs text-[#526174] mt-0.5">
            Every prospect enquiry with clear ownership and accountable next actions.
          </p>
        </div>

        <div className="flex items-center gap-3">
          <Link
            href="/enquiries/new"
            className="inline-flex items-center gap-1.5 h-8 px-3 text-xs font-semibold rounded bg-[#1648D8] !text-white hover:bg-[#1039B2] transition-colors shadow-xs"
          >
            <svg className="w-3.5 h-3.5 text-white" fill="none" viewBox="0 0 24 24" stroke="currentColor">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2.5} d="M12 4v16m8-8H4" />
            </svg>
            Create New Enquiry
          </Link>
        </div>
      </div>

      {/* Saved Views Tabs (Umb Reference Style) */}
      <div className="border-b border-[#DCE2EA] flex gap-2 overflow-x-auto scrollbar-none pt-2">
        {savedViews.map((v) => {
          const isSelected = currentView === v.id;
          return (
            <button
              key={v.id}
              onClick={() => updateParams({ view: v.id, page: 0 })}
              className={`pb-2.5 px-3 text-xs font-medium whitespace-nowrap border-b-2 transition-all ${
                isSelected
                  ? "border-[#1648D8] text-[#1648D8] font-bold"
                  : "border-transparent text-[#526174] hover:text-[#172334] hover:border-gray-300"
              }`}
            >
              {v.label}
            </button>
          );
        })}
      </div>

      {/* Filters & Search Toolbar */}
      <div className="bg-white p-3 rounded border border-[#DCE2EA] shadow-xs flex flex-wrap items-center justify-between gap-3 text-xs">
        {/* Search */}
        <form onSubmit={handleSearchSubmit} className="flex items-center gap-2 flex-1 min-w-[240px] max-w-sm">
          <div className="relative w-full">
            <input
              type="text"
              value={searchInput}
              onChange={(e) => setSearchInput(e.target.value)}
              placeholder="Search by client, reference or keyword…"
              className="w-full h-8 pl-8 pr-3 text-xs border border-[#CBD5E1] rounded focus:border-[#1648D8] focus:ring-1 focus:ring-[#1648D8]"
            />
            <svg
              className="w-3.5 h-3.5 text-gray-400 absolute left-2.5 top-2.5"
              fill="none"
              viewBox="0 0 24 24"
              stroke="currentColor"
            >
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M21 21l-6-6m2-5a7 7 0 11-14 0 7 7 0 0114 0z" />
            </svg>
          </div>
          <button
            type="submit"
            className="h-8 px-3 rounded bg-gray-100 hover:bg-gray-200 text-[#172334] font-medium transition-colors"
          >
            Search
          </button>
        </form>

        {/* Dropdown Filters */}
        <div className="flex flex-wrap items-center gap-2">
          {/* Stage Dropdown */}
          <select
            value={stage}
            onChange={(e) => updateParams({ stage: e.target.value, page: 0 })}
            className="h-8 px-2.5 text-xs bg-white border border-[#CBD5E1] rounded text-[#172334]"
          >
            <option value="">All Stages</option>
            {canonicalStages.map((s) => (
              <option key={s} value={s}>
                {stageLabels[s] || s}
              </option>
            ))}
          </select>

          {/* Owner Dropdown */}
          <select
            value={owner}
            onChange={(e) => updateParams({ owner: e.target.value, page: 0 })}
            className="h-8 px-2.5 text-xs bg-white border border-[#CBD5E1] rounded text-[#172334]"
          >
            <option value="">All Owners</option>
            {users.map((u) => (
              <option key={u.id} value={u.id}>
                {u.name}
              </option>
            ))}
          </select>

          {/* Service Dropdown */}
          <select
            value={service}
            onChange={(e) => updateParams({ service: e.target.value, page: 0 })}
            className="h-8 px-2.5 text-xs bg-white border border-[#CBD5E1] rounded text-[#172334]"
          >
            <option value="">All Services</option>
            {services.map((s) => (
              <option key={s.id} value={s.code}>
                {s.name}
              </option>
            ))}
          </select>

          {hasActiveFilters && (
            <button
              onClick={clearFilters}
              className="text-xs text-[#1648D8] hover:underline font-medium px-2 py-1"
            >
              Clear filters
            </button>
          )}
        </div>
      </div>

      {/* Matching Total Count Header */}
      <div className="flex items-center justify-between text-xs text-[#526174] px-1">
        <span>
          Showing <strong className="text-[#172334]">{enquiries.length}</strong> of{" "}
          <strong className="text-[#172334]">{totalCount}</strong> matching enquiries
        </span>
        {totalPages > 1 && (
          <span>
            Page <strong className="text-[#172334]">{page + 1}</strong> of {totalPages}
          </span>
        )}
      </div>

      {error && (
        <div className="p-4 bg-[#FEF2F2] border border-[#B91C1C]/20 text-[#B91C1C] rounded text-xs">
          {error}
        </div>
      )}

      {/* Main Table (Umb CRM compact table styling) */}
      <div className="bg-white rounded border border-[#DCE2EA] shadow-xs overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-xs text-left">
            <thead className="bg-[#F8FAFC] border-b border-[#DCE2EA] text-[#526174] font-semibold text-[11px] uppercase tracking-wider">
              <tr>
                <th className="py-3 px-4">Reference & Client</th>
                <th className="py-3 px-4">Practice Service</th>
                <th className="py-3 px-4">Lifecycle Stage</th>
                <th className="py-3 px-4">Owner</th>
                <th className="py-3 px-4">Next Action</th>
                <th className="py-3 px-4">Due Date</th>
                <th className="py-3 px-4 text-center">Channel</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#DCE2EA]">
              {loading ? (
                <tr>
                  <td colSpan={7} className="py-12 text-center text-[#526174]">
                    Loading records from database…
                  </td>
                </tr>
              ) : enquiries.length === 0 ? (
                <tr>
                  <td colSpan={7} className="py-12 text-center text-[#526174]">
                    No enquiries match the current filters.
                  </td>
                </tr>
              ) : (
                enquiries.map((enq) => {
                  const isOverdue =
                    enq.stage !== "closed" &&
                    enq.next_action_due &&
                    new Date(enq.next_action_due) < new Date();

                  return (
                    <tr
                      key={enq.id}
                      onClick={() => router.push(`/enquiries/${enq.id}`)}
                      className="hover:bg-[#F8FAFC] transition-colors cursor-pointer group"
                    >
                      {/* Reference & Client */}
                      <td className="py-2.5 px-4">
                        <div className="font-semibold text-[#1648D8] group-hover:underline">
                          {enq.display_id}
                        </div>
                        <div className="text-[#172334] font-medium truncate max-w-[170px]">
                          {enq.contact_name}
                        </div>
                      </td>

                      {/* Service */}
                      <td className="py-2.5 px-4 text-[#526174] max-w-[180px] truncate">
                        {enq.service_name || "General Advisory"}
                      </td>

                      {/* Stage */}
                      <td className="py-2.5 px-4">
                        <StatusBadge status={enq.stage} size="sm" />
                      </td>

                      {/* Owner */}
                      <td className="py-2.5 px-4 text-[#172334] whitespace-nowrap">
                        {enq.owner_name || <span className="text-gray-400">Unassigned</span>}
                      </td>

                      {/* Next Action */}
                      <td className="py-2.5 px-4 text-[#172334] max-w-[220px] truncate" title={enq.next_action || ""}>
                        {enq.next_action || "—"}
                      </td>

                      {/* Due Date */}
                      <td className={`py-2.5 px-4 whitespace-nowrap font-medium ${isOverdue ? "text-[#B91C1C]" : "text-[#526174]"}`}>
                        {isOverdue && <span className="mr-1 text-[10px] bg-red-50 text-red-700 px-1 py-0.5 rounded border border-red-200">OVERDUE</span>}
                        {enq.next_action_due ? dateOnly(enq.next_action_due) : "—"}
                      </td>

                      {/* Source Channel */}
                      <td className="py-2.5 px-4 text-center">
                        <span className="text-[10px] font-semibold uppercase px-1.5 py-0.5 rounded bg-gray-100 text-[#526174]">
                          {enq.source_channel.replace("_", " ")}
                        </span>
                      </td>
                    </tr>
                  );
                })
              )}
            </tbody>
          </table>
        </div>

        {/* Server Pagination Controls */}
        <div className="px-4 py-3 border-t border-[#DCE2EA] bg-[#F8FAFC] flex items-center justify-between text-xs">
          <div className="text-[#526174]">
            Showing page {page + 1} of {totalPages || 1}
          </div>

          <div className="flex items-center gap-2">
            <button
              onClick={() => updateParams({ page: Math.max(0, page - 1) })}
              disabled={page === 0 || loading}
              className="px-3 py-1.5 rounded border border-[#DCE2EA] bg-white text-[#172334] hover:bg-gray-50 disabled:opacity-40 disabled:cursor-not-allowed transition-colors"
            >
              ← Previous
            </button>
            <button
              onClick={() => updateParams({ page: page + 1 })}
              disabled={page + 1 >= totalPages || loading}
              className="px-3 py-1.5 rounded border border-[#DCE2EA] bg-white text-[#172334] hover:bg-gray-50 disabled:opacity-40 disabled:cursor-not-allowed transition-colors"
            >
              Next →
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
