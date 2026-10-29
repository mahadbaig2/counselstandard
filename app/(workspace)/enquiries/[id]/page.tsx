"use client";

import { useEffect, useState, use, Suspense } from "react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { StageProgressBar } from "../../../components/enquiries/stage-progress";
import { ActionDrawer } from "../../../components/enquiries/action-drawer";
import { StatusBadge } from "../../../components/ui/status-badge";
import {
  Enquiry,
  AuditEvent,
  EnquiryDocumentItem,
  StaffUser,
  dateTime,
  dateOnly,
  surfaceLabel,
  formatChannel,
  shortFileName,
  request,
} from "../../../lib/crm";

export default function EnquiryPage({ params }: { params: Promise<{ id: string }> }) {
  const resolvedParams = use(params);
  return (
    <Suspense fallback={<div className="p-8 text-center text-xs text-gray-500">Loading enquiry…</div>}>
      <EnquiryWorkspaceContent enquiryId={resolvedParams.id} />
    </Suspense>
  );
}

function EnquiryWorkspaceContent({ enquiryId }: { enquiryId: string }) {
  const router = useRouter();
  const searchParams = useSearchParams();

  const activeTab = searchParams.get("tab") || "overview";
  const actionQuery = searchParams.get("action");

  // State
  const [enquiry, setEnquiry] = useState<Enquiry | null>(null);
  const [audit, setAudit] = useState<AuditEvent[]>([]);
  const [documents, setDocuments] = useState<EnquiryDocumentItem[]>([]);
  const [integrations, setIntegrations] = useState<{
    links: {
      provider: string;
      resource_type: string;
      external_id?: string;
      web_url: string;
      sync_state: string;
      snapshot: Record<string, unknown>;
    }[];
    jobs?: {
      id: string;
      provider: string;
      operation: string;
      state: string;
      attempts: number;
      last_error?: string | null;
      technical_error?: string | null;
    }[];
  } | null>(null);
  const [conversation, setConversation] = useState<{
    id: string;
    status: string;
    messages: {
      id: string;
      direction: string;
      kind: string;
      body: string;
      created_at: string;
      state: string;
    }[];
  } | null>(null);
  const [users, setUsers] = useState<StaffUser[]>([]);

  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [drawerOpen, setDrawerOpen] = useState(Boolean(actionQuery));
  const [drawerAction, setDrawerAction] = useState<string | undefined>(
    actionQuery || undefined,
  );

  // Load enquiry and secondary data
  useEffect(() => {
    let active = true;

    async function loadRecord() {
      try {
        setLoading(true);
        setError(null);

        const [enq, aud, docs, usersList] = await Promise.all([
          request<Enquiry>(`/api/enquiries/${enquiryId}`),
          request<AuditEvent[]>(`/api/enquiries/${enquiryId}/audit`).catch(() => []),
          request<EnquiryDocumentItem[]>(`/api/enquiries/${enquiryId}/documents`).catch(
            () => [],
          ),
          request<StaffUser[]>("/api/users").catch(() => []),
        ]);

        if (active) {
          setEnquiry(enq);
          setAudit(aud);
          setDocuments(docs);
          setUsers(usersList);
        }

        // Secondary async loads
        request<{
          links: {
            provider: string;
            resource_type: string;
            external_id?: string;
            web_url: string;
            sync_state: string;
            snapshot: Record<string, unknown>;
          }[];
          jobs?: {
            id: string;
            provider: string;
            operation: string;
            state: string;
            attempts: number;
            last_error?: string | null;
            technical_error?: string | null;
          }[];
        }>(`/api/integrations/enquiries/${enquiryId}`)
          .then((res) => {
            if (active) setIntegrations(res);
          })
          .catch(() => {});

        request<{
          id: string;
          status: string;
          messages: {
            id: string;
            direction: string;
            kind: string;
            body: string;
            created_at: string;
            state: string;
          }[];
        }>(`/api/agent-control/enquiries/${enquiryId}/conversation`)
          .then((res) => {
            if (active) setConversation(res);
          })
          .catch(() => {});
      } catch (err: unknown) {
        if (active)
          setError(err instanceof Error ? err.message : "Unable to load enquiry.");
      } finally {
        if (active) setLoading(false);
      }
    }

    void loadRecord();
    return () => {
      active = false;
    };
  }, [enquiryId]);

  function switchTab(tab: string) {
    const params = new URLSearchParams(searchParams.toString());
    params.set("tab", tab);
    router.replace(`/enquiries/${enquiryId}?${params.toString()}`);
  }

  function openAction(actionKey?: string) {
    setDrawerAction(actionKey);
    setDrawerOpen(true);
  }

  function closeAction() {
    setDrawerOpen(false);
    const params = new URLSearchParams(searchParams.toString());
    params.delete("action");
    router.replace(`/enquiries/${enquiryId}?${params.toString()}`);
  }

  function handleRecordUpdated(updated: Enquiry) {
    setEnquiry(updated);
    request<AuditEvent[]>(`/api/enquiries/${enquiryId}/audit`)
      .then(setAudit)
      .catch(() => {});
  }

  if (loading && !enquiry) {
    return (
      <div className="p-12 text-center text-xs text-[#526174]">
        Loading enquiry…
      </div>
    );
  }

  if (error || !enquiry) {
    return (
      <div className="p-8 max-w-lg mx-auto">
        <div className="p-4 bg-[#FEF2F2] border border-[#B91C1C]/20 text-[#B91C1C] rounded text-xs mb-4">
          {error || "Enquiry not found."}
        </div>
        <Link
          href="/enquiries"
          className="text-xs text-[#1648D8] font-medium hover:underline"
        >
          ← Return to enquiries list
        </Link>
      </div>
    );
  }

  const isOverdue =
    enquiry.stage !== "closed" &&
    enquiry.next_action_due &&
    new Date(enquiry.next_action_due) < new Date();

  const asanaLink = integrations?.links?.find((l) => l.provider === "asana");
  const failedSpJob = integrations?.jobs?.find(
    (j) => j.provider === "sharepoint" && j.state === "failed",
  );
  const verifiedDocsCount = documents.filter(
    (d) => d.filing_state === "verified",
  ).length;

  return (
    <div className="flex flex-col min-h-full">
      {/* 8-Stage Progress Breadcrumb Pipeline */}
      <StageProgressBar currentStage={enquiry.stage} />

      {/* Main Workspace Header */}
      <div className="bg-white border-b border-[#DCE2EA] px-6 py-4 shadow-xs">
        <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
          {/* Record Identity & Breadcrumbs */}
          <div>
            <div className="flex items-center gap-2 text-xs text-[#526174] mb-1">
              <Link
                href="/enquiries"
                className="hover:text-[#1648D8] transition-colors"
              >
                Enquiries
              </Link>
              <span>/</span>
              <span className="font-semibold text-[#1648D8]">
                {enquiry.display_id}
              </span>
              <span>/</span>
              <span className="text-[#172334] capitalize">{activeTab}</span>
            </div>

            <div className="flex items-center gap-3">
              <h1 className="text-xl font-bold text-[#172334] tracking-tight">
                {enquiry.contact_name}
              </h1>
              <StatusBadge status={enquiry.stage} />
            </div>

            <div className="text-xs text-[#526174] flex flex-wrap items-center gap-x-4 gap-y-1 mt-1">
              <span>
                <strong>Service:</strong>{" "}
                {enquiry.service_name || "Commercial Advisory"}
              </span>
              <span>·</span>
              <span>
                <strong>Owner:</strong>{" "}
                {enquiry.owner_name ? (
                  <span className="text-[#172334] font-medium">
                    {enquiry.owner_name}
                  </span>
                ) : (
                  <span className="text-[#854D0E] font-medium">Unassigned</span>
                )}
              </span>
              <span>·</span>
              <span>
                <strong>Source:</strong> {formatChannel(enquiry.source_channel)}
              </span>
            </div>
          </div>

          {/* Primary Action Button */}
          <div className="flex items-center gap-2 shrink-0">
            <button
              onClick={() => openAction()}
              className="inline-flex items-center gap-1.5 px-4 py-2 text-xs font-semibold rounded bg-[#1648D8] !text-white hover:bg-[#1039B2] transition-colors shadow-xs"
            >
              <svg
                className="w-4 h-4 text-white"
                fill="none"
                viewBox="0 0 24 24"
                stroke="currentColor"
              >
                <path
                  strokeLinecap="round"
                  strokeLinejoin="round"
                  strokeWidth={2}
                  d="M11 5H6a2 2 0 00-2 2v11a2 2 0 002 2h11a2 2 0 002-2v-5m-1.414-9.414a2 2 0 112.828 2.828L11.828 15H9v-2.828l8.586-8.586z"
                />
              </svg>
              Update enquiry
            </button>
          </div>
        </div>

        {/* Compact Workflow Status Strip */}
        <div className="mt-4 pt-3 border-t border-[#F1F5F9] grid grid-cols-1 sm:grid-cols-3 gap-3 text-xs bg-[#F8FAFC] p-2.5 rounded border border-[#E2E8F0]">
          {/* Next Action & Due */}
          <div className="min-w-0">
            <span className="text-[10px] uppercase font-bold text-[#526174] block">
              Next action
            </span>
            <div className="flex items-center gap-2 mt-0.5">
              <span
                className="font-semibold text-[#172334] truncate"
                title={enquiry.next_action || ""}
              >
                {enquiry.next_action || "None assigned"}
              </span>
              {isOverdue && (
                <span className="text-[10px] font-bold bg-red-100 text-red-700 px-1 rounded shrink-0">
                  OVERDUE
                </span>
              )}
            </div>
            {enquiry.next_action_due && (
              <span
                className={`text-[11px] ${
                  isOverdue ? "text-[#B91C1C] font-semibold" : "text-[#526174]"
                }`}
              >
                Due {dateTime(enquiry.next_action_due)}
              </span>
            )}
          </div>

          {/* Conversation Handler */}
          <div>
            <span className="text-[10px] uppercase font-bold text-[#526174] block">
              WhatsApp thread
            </span>
            <div className="flex items-center gap-1.5 mt-0.5">
              <span
                className={`w-2 h-2 rounded-full ${
                  conversation?.status === "human"
                    ? "bg-amber-500"
                    : conversation
                    ? "bg-emerald-500"
                    : "bg-gray-300"
                }`}
              />
              <span className="font-medium text-[#172334]">
                {conversation?.status === "human"
                  ? "Staff handling (Takeover active)"
                  : conversation
                  ? "Assistant handling"
                  : "No active WhatsApp thread"}
              </span>
            </div>
          </div>

          {/* Quick Contact Link */}
          <div className="min-w-0">
            <span className="text-[10px] uppercase font-bold text-[#526174] block">
              Client contact
            </span>
            <div className="mt-0.5 truncate">
              <Link
                href={`/enquiries/contacts/${enquiry.contact_id}`}
                className="text-xs font-semibold text-[#1648D8] hover:underline"
              >
                View contact ({enquiry.contact_phone || enquiry.contact_email || "Direct"}) →
              </Link>
            </div>
          </div>
        </div>

        {/* Horizontal Navigation Tabs */}
        <div className="flex gap-6 mt-4 border-b border-transparent -mb-[17px] overflow-x-auto">
          {[
            { id: "overview", label: "Overview & Facts" },
            {
              id: "conversation",
              label: `WhatsApp Thread (${conversation?.messages.length || 0})`,
            },
            { id: "documents", label: `Documents (${documents.length})` },
            { id: "activity", label: `Audit Trail (${audit.length})` },
          ].map((tab) => {
            const isSelected = activeTab === tab.id;
            return (
              <button
                key={tab.id}
                onClick={() => switchTab(tab.id)}
                className={`pb-2.5 text-xs font-semibold border-b-2 whitespace-nowrap transition-all ${
                  isSelected
                    ? "border-[#1648D8] text-[#1648D8]"
                    : "border-transparent text-[#526174] hover:text-[#172334]"
                }`}
              >
                {tab.label}
              </button>
            );
          })}
        </div>
      </div>

      {/* Main Tab Content Area */}
      <div className="flex-1 p-6 max-w-7xl mx-auto w-full">
        {/* TAB 1: OVERVIEW & FACTS */}
        {activeTab === "overview" && (
          <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
            {/* Left 2 Cols: Intake Statement, Facts Table, Qualification */}
            <div className="lg:col-span-2 space-y-6">
              {/* Original Request Statement */}
              <div className="bg-white rounded border border-[#DCE2EA] shadow-xs p-5">
                <h2 className="text-xs font-bold uppercase tracking-wider text-[#526174] mb-2">
                  Original Intake Request
                </h2>
                <div className="text-sm text-[#172334] leading-relaxed bg-[#F8FAFC] p-4 rounded border border-[#E2E8F0]">
                  {enquiry.original_request}
                </div>
              </div>

              {/* Confirmed Structured Facts Table */}
              <div className="bg-white rounded border border-[#DCE2EA] shadow-xs overflow-hidden">
                <div className="px-5 py-3 border-b border-[#DCE2EA] bg-[#F8FAFC]">
                  <h2 className="text-xs font-bold uppercase tracking-wider text-[#526174]">
                    Extracted & Confirmed Facts
                  </h2>
                </div>
                {enquiry.confirmed_facts &&
                Object.keys(enquiry.confirmed_facts).length > 0 ? (
                  <div className="divide-y divide-[#E2E8F0]">
                    {Object.entries(enquiry.confirmed_facts).map(([key, val]) => (
                      <div
                        key={key}
                        className="px-5 py-2.5 flex items-center justify-between text-xs"
                      >
                        <span className="font-semibold text-[#526174] capitalize">
                          {key.replaceAll("_", " ")}
                        </span>
                        <span className="font-medium text-[#172334]">
                          {typeof val === "object"
                            ? JSON.stringify(val)
                            : String(val)}
                        </span>
                      </div>
                    ))}
                  </div>
                ) : (
                  <div className="p-6 text-center text-xs text-[#526174]">
                    No additional structured facts recorded yet.
                  </div>
                )}
              </div>

              {/* Qualification & Decision Notes if Recorded */}
              {(enquiry.qualification_summary ||
                enquiry.meeting_outcome ||
                enquiry.management_decision) && (
                <div className="bg-white rounded border border-[#DCE2EA] shadow-xs p-5 space-y-4">
                  <h2 className="text-xs font-bold uppercase tracking-wider text-[#526174]">
                    Stage Notes & Decisions
                  </h2>

                  {enquiry.qualification_summary && (
                    <div className="bg-[#EDF3FF]/40 border-l-2 border-[#1648D8] p-3 text-xs">
                      <span className="font-bold text-[#1648D8] block mb-0.5">
                        Qualification summary:
                      </span>
                      <p className="text-[#172334] leading-relaxed">
                        {enquiry.qualification_summary}
                      </p>
                    </div>
                  )}

                  {enquiry.meeting_outcome && (
                    <div className="bg-[#FEFCE8]/60 border-l-2 border-[#854D0E] p-3 text-xs">
                      <span className="font-bold text-[#854D0E] block mb-0.5">
                        Consultation outcome:
                      </span>
                      <p className="text-[#172334] leading-relaxed">
                        {enquiry.meeting_outcome}
                      </p>
                    </div>
                  )}

                  {enquiry.management_decision && (
                    <div className="bg-[#F0FDF4]/60 border-l-2 border-[#166534] p-3 text-xs">
                      <span className="font-bold text-[#166534] block mb-0.5">
                        Management decision:
                      </span>
                      <p className="text-[#172334] leading-relaxed">
                        {enquiry.management_decision}
                      </p>
                    </div>
                  )}
                </div>
              )}
            </div>

            {/* Right 1 Col: Connected Integrations (Asana & SharePoint Cards) */}
            <div className="space-y-6">
              {/* Asana Task Card */}
              <div className="bg-white rounded border border-[#DCE2EA] shadow-xs p-5">
                <div className="flex items-center justify-between mb-2">
                  <div className="flex items-center gap-2">
                    <div className="w-5 h-5 rounded bg-pink-100 text-pink-700 flex items-center justify-center font-bold text-[10px]">
                      A
                    </div>
                    <h3 className="text-xs font-bold text-[#172334]">
                      Asana Task
                    </h3>
                  </div>
                  {asanaLink ? (
                    <span className="text-[10px] font-semibold px-2 py-0.5 rounded bg-emerald-50 text-emerald-700 border border-emerald-200">
                      Synced
                    </span>
                  ) : (
                    <span className="text-[10px] font-semibold px-2 py-0.5 rounded bg-[#F5F7FA] text-[#526174] border border-[#DCE2EA]">
                      Not linked
                    </span>
                  )}
                </div>
                <p className="text-xs text-[#526174] mb-3">
                  Tracks enquiry owner, stage, and follow-up deadline in Asana.
                </p>

                {asanaLink ? (
                  <div className="bg-[#F8FAFC] p-3 rounded border border-[#E2E8F0] text-xs space-y-1.5">
                    <div className="font-semibold text-[#172334] truncate">
                      {(asanaLink.snapshot as { name?: string })?.name ||
                        `${enquiry.display_id} · ${enquiry.contact_name}`}
                    </div>
                    <div className="text-[11px] text-[#526174]">
                      Task ID:{" "}
                      <code className="font-mono text-gray-700">
                        {asanaLink.external_id}
                      </code>
                    </div>
                    <a
                      href={asanaLink.web_url || "#"}
                      target="_blank"
                      rel="noreferrer"
                      className="inline-block text-xs font-semibold text-[#1648D8] hover:underline mt-1"
                    >
                      Open in Asana →
                    </a>
                  </div>
                ) : (
                  <div className="p-3 bg-[#F8FAFC] border border-[#E2E8F0] rounded text-center text-xs text-[#526174]">
                    No Asana task linked for this enquiry.
                  </div>
                )}
              </div>

              {/* SharePoint Matter Files Card */}
              <div className="bg-white rounded border border-[#DCE2EA] shadow-xs p-5">
                <div className="flex items-center justify-between mb-2">
                  <div className="flex items-center gap-2">
                    <div className="w-5 h-5 rounded bg-teal-100 text-teal-700 flex items-center justify-center font-bold text-[10px]">
                      S
                    </div>
                    <h3 className="text-xs font-bold text-[#172334]">
                      SharePoint Filing
                    </h3>
                  </div>
                  {failedSpJob ? (
                    <span className="text-[10px] font-semibold px-2 py-0.5 rounded bg-amber-50 text-[#854D0E] border border-amber-200">
                      Needs attention
                    </span>
                  ) : verifiedDocsCount > 0 ? (
                    <span className="text-[10px] font-semibold px-2 py-0.5 rounded bg-emerald-50 text-emerald-700 border border-emerald-200">
                      Verified
                    </span>
                  ) : documents.length > 0 ? (
                    <span className="text-[10px] font-semibold px-2 py-0.5 rounded bg-blue-50 text-[#1648D8] border border-blue-200">
                      Pending filing
                    </span>
                  ) : (
                    <span className="text-[10px] font-semibold px-2 py-0.5 rounded bg-[#F5F7FA] text-[#526174] border border-[#DCE2EA]">
                      No files
                    </span>
                  )}
                </div>
                <p className="text-xs text-[#526174] mb-3">
                  Matter folder for client uploads and generated reports.
                </p>

                <div className="bg-[#F8FAFC] p-3 rounded border border-[#E2E8F0] text-xs space-y-1.5">
                  <div className="font-mono text-[11px] text-gray-600 truncate">
                    sites/Matters/{enquiry.display_id}/
                  </div>
                  {failedSpJob ? (
                    <div className="text-[11px] text-[#B91C1C] font-medium">
                      {failedSpJob.last_error || "Upload interrupted. Ready to retry."}
                    </div>
                  ) : documents.length > 0 ? (
                    <div className="text-[11px] text-[#526174]">
                      {verifiedDocsCount} of {documents.length}{" "}
                      {documents.length === 1 ? "document" : "documents"} filed in SharePoint
                    </div>
                  ) : (
                    <div className="text-[11px] text-[#526174]">
                      No documents uploaded for this enquiry yet
                    </div>
                  )}
                  <button
                    onClick={() => switchTab("documents")}
                    className="text-xs font-semibold text-[#1648D8] hover:underline mt-1"
                  >
                    View documents →
                  </button>
                </div>
              </div>
            </div>
          </div>
        )}

        {/* TAB 2: WHATSAPP CONVERSATION */}
        {activeTab === "conversation" && (
          <div className="bg-white rounded border border-[#DCE2EA] shadow-xs max-w-4xl mx-auto overflow-hidden flex flex-col h-[600px]">
            {/* Thread Header with Takeover status */}
            <div className="px-5 py-3 border-b border-[#DCE2EA] bg-[#F8FAFC] flex items-center justify-between">
              <div className="flex items-center gap-3">
                <div className="w-8 h-8 rounded-full bg-[#1648D8] text-white flex items-center justify-center font-bold text-xs">
                  {enquiry.contact_name[0]}
                </div>
                <div>
                  <div className="font-bold text-xs text-[#172334]">
                    {enquiry.contact_name} ({enquiry.contact_phone || "WhatsApp"})
                  </div>
                  <div className="text-[11px] text-[#526174]">
                    Handling:{" "}
                    <strong>
                      {conversation?.status === "human"
                        ? "Staff takeover active"
                        : "Automated assistant"}
                    </strong>
                  </div>
                </div>
              </div>

              {/* Takeover & Release Buttons */}
              <div>
                {conversation?.status === "human" ? (
                  <button
                    onClick={async () => {
                      if (!conversation) return;
                      await request(
                        `/api/agent-control/conversations/${conversation.id}/release`,
                        undefined,
                        { method: "POST" },
                      );
                      window.location.reload();
                    }}
                    className="px-3 py-1 text-xs font-semibold rounded border border-[#DCE2EA] bg-white text-[#526174] hover:bg-gray-50 transition-colors"
                  >
                    Return to assistant
                  </button>
                ) : (
                  <button
                    onClick={async () => {
                      if (!conversation) return;
                      await request(
                        `/api/agent-control/conversations/${conversation.id}/handoff`,
                        undefined,
                        { method: "POST" },
                      );
                      window.location.reload();
                    }}
                    className="px-3 py-1 text-xs font-semibold rounded bg-amber-500 !text-white hover:bg-amber-600 transition-colors shadow-xs"
                  >
                    Take over thread
                  </button>
                )}
              </div>
            </div>

            {/* Chat Timeline Scroll Pane */}
            <div className="flex-1 overflow-y-auto p-5 space-y-3 bg-[#F5F7FA]">
              {conversation?.messages && conversation.messages.length > 0 ? (
                conversation.messages.map((m) => {
                  const isInbound = m.direction === "inbound";
                  return (
                    <div
                      key={m.id}
                      className={`flex flex-col ${
                        isInbound ? "items-start" : "items-end"
                      }`}
                    >
                      <div
                        className={`max-w-[75%] rounded-lg p-3 text-xs leading-relaxed shadow-2xs ${
                          isInbound
                            ? "bg-white text-[#172334] border border-[#DCE2EA]"
                            : "bg-[#1648D8] text-white"
                        }`}
                      >
                        <p>{m.body}</p>
                      </div>
                      <div className="flex items-center gap-1.5 mt-1 text-[10px] text-[#526174]">
                        <span>{dateTime(m.created_at)}</span>
                        {!isInbound && <span>· Delivered</span>}
                      </div>
                    </div>
                  );
                })
              ) : (
                <div className="h-full flex items-center justify-center text-xs text-[#526174]">
                  No WhatsApp messages recorded for this enquiry yet.
                </div>
              )}
            </div>

            {/* Composer */}
            <div className="p-3 border-t border-[#DCE2EA] bg-white">
              <div className="flex gap-2">
                <input
                  type="text"
                  placeholder="Write a reply to send via WhatsApp…"
                  className="flex-1 border border-[#CBD5E1] rounded px-3 py-2 text-xs focus:ring-1 focus:ring-[#1648D8]"
                />
                <button
                  type="button"
                  className="px-4 py-2 bg-[#1648D8] !text-white font-medium text-xs rounded hover:bg-[#1039B2] transition-colors"
                >
                  Send
                </button>
              </div>
            </div>
          </div>
        )}

        {/* TAB 3: DOCUMENTS */}
        {activeTab === "documents" && (
          <div className="bg-white rounded border border-[#DCE2EA] shadow-xs overflow-hidden">
            <div className="px-5 py-3.5 border-b border-[#DCE2EA] flex items-center justify-between bg-[#F8FAFC]">
              <div>
                <h2 className="text-sm font-bold text-[#172334]">Documents</h2>
                <p className="text-xs text-[#526174]">
                  Uploaded files, text extraction, preliminary reading, and SharePoint filing status.
                </p>
              </div>
            </div>

            <div className="overflow-x-auto">
              <table className="w-full text-xs text-left">
                <thead className="bg-[#F1F5F9]/60 border-b border-[#DCE2EA] text-[#526174] uppercase text-[10px] font-semibold tracking-wider">
                  <tr>
                    <th className="py-2.5 px-4">Document</th>
                    <th className="py-2.5 px-4">Extraction</th>
                    <th className="py-2.5 px-4">Assessment & Report</th>
                    <th className="py-2.5 px-4">SharePoint Filing</th>
                    <th className="py-2.5 px-4">Received</th>
                    <th className="py-2.5 px-4 text-right">Action</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#DCE2EA]">
                  {documents.length === 0 ? (
                    <tr>
                      <td colSpan={6} className="py-8 text-center text-[#526174]">
                        No documents uploaded for this enquiry.
                      </td>
                    </tr>
                  ) : (
                    documents.map((doc) => {
                      const isBlocked =
                        doc.extraction_state === "failed" ||
                        doc.report_state === "blocked" ||
                        doc.report_state === "needs_review";
                      return (
                        <tr
                          key={doc.id}
                          className="hover:bg-[#F8FAFC] transition-colors"
                        >
                          <td className="py-3 px-4">
                            <div className="font-semibold text-[#172334]">
                              {shortFileName(doc.file_name)}
                            </div>
                            {doc.last_error && (
                              <div className="text-[11px] text-[#854D0E] mt-0.5">
                                {doc.last_error}
                              </div>
                            )}
                          </td>
                          <td className="py-3 px-4">
                            <StatusBadge
                              status={
                                doc.extraction_state === "failed"
                                  ? "failed"
                                  : doc.extraction_state
                              }
                              label={
                                doc.extraction_state === "failed"
                                  ? "Clearer file needed"
                                  : doc.extraction_state === "ready"
                                  ? "Ready"
                                  : "Reading"
                              }
                              size="sm"
                            />
                          </td>
                          <td className="py-3 px-4">
                            <StatusBadge
                              status={isBlocked ? "needs_review" : "ready"}
                              label={
                                doc.extraction_state === "failed"
                                  ? "Blocked: clearer file needed"
                                  : doc.report_state === "blocked" ||
                                    doc.report_state === "needs_review"
                                  ? "Needs review"
                                  : "Ready"
                              }
                              size="sm"
                            />
                          </td>
                          <td className="py-3 px-4">
                            <StatusBadge
                              status={doc.filing_state}
                              label={
                                doc.filing_state === "verified"
                                  ? "Verified"
                                  : doc.filing_state === "failed"
                                  ? "Needs retry"
                                  : "Pending"
                              }
                              size="sm"
                            />
                          </td>
                          <td className="py-3 px-4 text-[#526174] whitespace-nowrap">
                            {dateOnly(doc.created_at)}
                          </td>
                          <td className="py-3 px-4 text-right whitespace-nowrap">
                            <Link
                              href={`/enquiries/${enquiry.id}/documents/${doc.id}`}
                              className="text-xs font-semibold text-[#1648D8] hover:underline"
                            >
                              Review document →
                            </Link>
                          </td>
                        </tr>
                      );
                    })
                  )}
                </tbody>
              </table>
            </div>
          </div>
        )}

        {/* TAB 4: AUDIT TRAIL */}
        {activeTab === "activity" && (
          <div className="bg-white rounded border border-[#DCE2EA] shadow-xs p-6 max-w-4xl mx-auto">
            <h2 className="text-sm font-bold text-[#172334] mb-1">
              Audit Trail
            </h2>
            <p className="text-xs text-[#526174] mb-6">
              Chronological log of updates made by staff, integrations, and connected assistants.
            </p>

            <div className="relative pl-6 space-y-6 before:absolute before:left-2 before:top-2 before:bottom-2 before:w-0.5 before:bg-[#DCE2EA]">
              {audit.length === 0 ? (
                <div className="text-xs text-[#526174]">
                  No audit entries recorded.
                </div>
              ) : (
                audit.map((entry) => (
                  <div key={entry.id} className="relative">
                    <div className="w-2.5 h-2.5 rounded-full bg-[#1648D8] absolute -left-[21px] top-1 border-2 border-white" />
                    <div>
                      <div className="flex items-center gap-2 text-xs">
                        <span className="font-bold text-[#172334]">
                          {entry.actor_name}
                        </span>
                        <span className="text-[10px] px-1.5 py-0.2 rounded bg-gray-100 text-gray-600">
                          {surfaceLabel(entry.client_surface)}
                        </span>
                        <span className="text-[11px] text-[#526174]">
                          {dateTime(entry.timestamp)}
                        </span>
                      </div>
                      <div className="text-xs text-[#172334] font-medium mt-0.5">
                        Action:{" "}
                        <code className="text-[#1648D8] bg-[#EDF3FF] px-1.5 py-0.5 rounded">
                          {entry.operation.replaceAll("_", " ")}
                        </code>
                      </div>
                    </div>
                  </div>
                ))
              )}
            </div>
          </div>
        )}
      </div>

      {/* Contextual Action Drawer */}
      <ActionDrawer
        enquiry={enquiry}
        isOpen={drawerOpen}
        onClose={closeAction}
        onSuccess={handleRecordUpdated}
        users={users}
        defaultAction={drawerAction}
      />
    </div>
  );
}
