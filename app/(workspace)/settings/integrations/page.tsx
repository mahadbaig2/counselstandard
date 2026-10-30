"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { request, dateTime } from "@/app/lib/crm";
import { StatusBadge } from "@/app/components/ui/status-badge";

interface IntegrationCard {
  id: string;
  providerKey: string;
  name: string;
  provider: string;
  connectionStatus: string;
  description: string;
  summaryDetails: Record<string, string>;
  technicalDetails: Record<string, string>;
  last_verified: string;
}

const integrationCards: IntegrationCard[] = [
  {
    id: "meta-whatsapp",
    providerKey: "whatsapp",
    name: "WhatsApp Business",
    provider: "Meta Cloud API",
    connectionStatus: "Connected",
    description:
      "Captures inbound client messages, enforces the 24-hour reply window, and delivers approved staff replies.",
    summaryDetails: {
      "Channel": "Client intake & messaging",
      "Reply window": "24-hour session rule active",
      "Approval gate": "Required for fee & legal proposals",
    },
    technicalDetails: {
      "Webhook signature": "HMAC-SHA256 verified",
      "Phone number ID": "34918204918204",
      "Outbound mode": "Queued delivery",
    },
    last_verified: "2026-10-29T13:45:00Z",
  },
  {
    id: "composio-asana",
    providerKey: "asana",
    name: "Asana Matter Board",
    provider: "Asana Workspace",
    connectionStatus: "Connected",
    description:
      "Synchronises enquiry stage, assigned owner, next action, and due dates with the firm's commercial matter board.",
    summaryDetails: {
      "Project board": "Alder Legal · Inbound Matters 2026",
      "Sync direction": "Two-way stage & owner sync",
      "Matter closure": "Completes task when enquiry closes",
    },
    technicalDetails: {
      "Adapter": "Composio Asana Connector",
      "Task mapping": "1-to-1 by enquiry ID",
    },
    last_verified: "2026-10-29T13:52:00Z",
  },
  {
    id: "composio-sharepoint",
    providerKey: "sharepoint",
    name: "SharePoint Document Library",
    provider: "Microsoft 365",
    connectionStatus: "Connected",
    description:
      "Files uploaded client documents and approved consultation reports into each matter's SharePoint folder.",
    summaryDetails: {
      "Destination library": "AlderLegal / Shared Documents / Matters",
      "Folder structure": "One folder per enquiry reference",
      "Retry handling": "Automatic queue with manual retry",
    },
    technicalDetails: {
      "Adapter": "Microsoft Graph / Composio",
      "Integrity check": "SHA-256 digest recorded on upload",
    },
    last_verified: "2026-10-29T13:40:00Z",
  },
];

export default function IntegrationsSettingsPage() {
  const [queue, setQueue] = useState<{ events: any[]; jobs: any[] }>({ events: [], jobs: [] });
  const [loading, setLoading] = useState(true);
  const [retryingId, setRetryingId] = useState<string | null>(null);
  const [feedback, setFeedback] = useState<string | null>(null);

  const fetchQueue = async () => {
    try {
      setLoading(true);
      const data = await request<any>("/integrations/queue");
      setQueue(data || { events: [], jobs: [] });
    } catch (err: unknown) {
      console.error("Failed to load queue:", err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void fetchQueue();
  }, []);

  const handleRetry = async (kind: "event" | "job", itemId: string) => {
    setRetryingId(itemId);
    setFeedback(null);
    try {
      await request(`/integrations/retry/${kind}/${itemId}`, { method: "POST" });
      setFeedback("Upload queued for retry.");
      await fetchQueue();
    } catch (err: unknown) {
      setFeedback(`Retry failed: ${err instanceof Error ? err.message : "Request error"}`);
    } finally {
      setRetryingId(null);
    }
  };

  const handleProcessOnce = async () => {
    setFeedback(null);
    try {
      await request<any>("/integrations/process-once", { method: "POST" });
      setFeedback("Integration queue processed.");
      await fetchQueue();
    } catch (err: unknown) {
      setFeedback(`Process trigger failed: ${err instanceof Error ? err.message : "Request error"}`);
    }
  };

  const totalQueued = queue.jobs.length + queue.events.length;

  return (
    <div className="max-w-6xl mx-auto p-6 space-y-6">
      {/* Page Header */}
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-xl font-semibold text-[#172334]">Integrations</h1>
          <p className="text-xs text-[#526174] mt-1">
            Connection status, service health, and pending sync jobs for WhatsApp, Asana, and SharePoint.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <button
            onClick={handleProcessOnce}
            className="px-3.5 py-1.5 rounded border border-[#DCE2EA] bg-white hover:bg-[#F8FAFC] text-[#172334] text-xs font-medium"
          >
            Process queue now
          </button>
        </div>
      </div>

      {feedback && (
        <div className="p-3 bg-emerald-50 border border-emerald-200 text-emerald-800 rounded text-xs">
          {feedback}
        </div>
      )}

      {/* Integration Cards */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-5">
        {integrationCards.map((card) => {
          const pendingForProvider = queue.jobs.filter(
            (j) => (j.provider || "").toLowerCase() === card.providerKey
          ).length;

          return (
            <div
              key={card.id}
              className="bg-white rounded border border-[#DCE2EA] p-5 shadow-2xs space-y-4 flex flex-col justify-between"
            >
              <div>
                <div className="flex items-center justify-between mb-2">
                  <span className="text-[11px] font-semibold text-[#526174] uppercase tracking-wider">
                    {card.provider}
                  </span>
                  <StatusBadge status="verified" label={card.connectionStatus} />
                </div>
                <h3 className="text-sm font-semibold text-[#172334]">{card.name}</h3>
                <p className="text-xs text-[#526174] mt-1 leading-relaxed">{card.description}</p>

                {/* Summary details */}
                <div className="mt-4 pt-3 border-t border-[#DCE2EA] space-y-2 text-xs">
                  {Object.entries(card.summaryDetails).map(([k, v]) => (
                    <div key={k} className="flex justify-between items-start gap-2 text-[11px]">
                      <span className="text-[#526174]">{k}</span>
                      <span className="font-medium text-[#172334] text-right">{v}</span>
                    </div>
                  ))}
                </div>

                {/* Collapsible technical details */}
                <details className="mt-3 pt-2 border-t border-[#DCE2EA] text-[11px] text-[#526174]">
                  <summary className="cursor-pointer font-semibold hover:text-[#172334] select-none">
                    Technical details
                  </summary>
                  <div className="mt-2 space-y-1.5 font-mono text-[10px] bg-[#F8FAFC] p-2.5 rounded border border-[#DCE2EA]">
                    {Object.entries(card.technicalDetails).map(([k, v]) => (
                      <div key={k} className="flex justify-between gap-2">
                        <span className="text-[#526174]">{k}:</span>
                        <span className="text-[#172334] text-right">{v}</span>
                      </div>
                    ))}
                  </div>
                </details>
              </div>

              <div className="pt-3 border-t border-[#DCE2EA] text-[11px] text-[#526174] flex items-center justify-between">
                <span>Checked: {dateTime(card.last_verified)}</span>
                {pendingForProvider > 0 ? (
                  <span className="text-amber-700 font-semibold">
                    {pendingForProvider} {pendingForProvider === 1 ? "upload awaiting retry" : "jobs awaiting retry"}
                  </span>
                ) : (
                  <span className="text-emerald-700 font-semibold">Healthy</span>
                )}
              </div>
            </div>
          );
        })}
      </div>

      {/* Recovery Queue */}
      <div className="bg-white rounded border border-[#DCE2EA] shadow-2xs overflow-hidden">
        <div className="px-6 py-4 border-b border-[#DCE2EA] flex items-center justify-between">
          <div>
            <h2 className="text-sm font-semibold text-[#172334]">Pending retries</h2>
            <p className="text-xs text-[#526174] mt-0.5">
              Interrupted uploads or sync jobs ready to retry.
            </p>
          </div>
          <span className="text-xs px-2.5 py-0.5 rounded bg-[#F8FAFC] border border-[#DCE2EA] text-[#172334] font-medium">
            {totalQueued} {totalQueued === 1 ? "queued item" : "queued items"}
          </span>
        </div>

        {loading ? (
          <div className="p-8 text-center text-xs text-[#526174]">Loading queue…</div>
        ) : totalQueued === 0 ? (
          <div className="p-8 text-center text-xs text-[#526174]">
            All integration queues are clear.
          </div>
        ) : (
          <table className="w-full text-left text-xs">
            <thead>
              <tr className="bg-[#F8FAFC] border-b border-[#DCE2EA] text-[#526174] font-semibold">
                <th className="py-2.5 px-6">Service</th>
                <th className="py-2.5 px-4">Action</th>
                <th className="py-2.5 px-4">Enquiry</th>
                <th className="py-2.5 px-4">Status</th>
                <th className="py-2.5 px-6 text-right">Action</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#DCE2EA]">
              {queue.jobs.map((j) => {
                const displayRef =
                  j.enquiry_reference ||
                  (j.enquiry_id ? j.enquiry_id.replace("enq-ald-", "ALD-ENQ-") : "—");
                const operationLabel =
                  j.operation_label ||
                  (j.operation === "upload_file" ? "SharePoint upload" : j.operation);
                const summaryError =
                  j.summary_error || "Upload interrupted. Ready to retry.";

                return (
                  <tr key={j.id} className="hover:bg-[#F8FAFC]">
                    <td className="py-3 px-6 font-semibold text-[#172334]">
                      {j.provider === "sharepoint"
                        ? "SharePoint"
                        : j.provider === "asana"
                        ? "Asana"
                        : j.provider}
                    </td>
                    <td className="py-3 px-4 text-[#172334] font-medium">{operationLabel}</td>
                    <td className="py-3 px-4">
                      {j.enquiry_id ? (
                        <Link
                          href={`/enquiries/${j.enquiry_id}`}
                          className="font-semibold text-[#1648D8] hover:underline"
                        >
                          {displayRef}
                        </Link>
                      ) : (
                        <span className="text-[#526174]">{displayRef}</span>
                      )}
                    </td>
                    <td className="py-3 px-4">
                      <div className="text-[#B45309] font-medium">{summaryError}</div>
                      {j.last_error && (
                        <details className="mt-1 text-[10px] text-[#526174]">
                          <summary className="cursor-pointer font-semibold hover:text-[#172334] select-none">
                            Technical details
                          </summary>
                          <div className="mt-1 font-mono bg-[#F8FAFC] p-1.5 rounded border border-[#DCE2EA]">
                            {j.last_error} (attempt {j.attempts})
                          </div>
                        </details>
                      )}
                    </td>
                    <td className="py-3 px-6 text-right">
                      <button
                        onClick={() => handleRetry("job", j.id)}
                        disabled={retryingId === j.id}
                        className="px-3 py-1.5 rounded bg-[#1648D8] hover:bg-[#1039B2] text-white font-medium text-xs disabled:opacity-50"
                      >
                        {retryingId === j.id ? "Retrying…" : "Retry upload"}
                      </button>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        )}
      </div>
    </div>
  );
}
