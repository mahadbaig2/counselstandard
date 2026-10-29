"use client";

import { use, useState } from "react";
import Link from "next/link";
import { useStaff } from "@/app/components/staff-gate";
import { dateTime } from "@/app/lib/crm";
import { StatusBadge } from "@/app/components/ui/status-badge";
import { Icon } from "@/app/components/ui";

export default function AutomationRunDetailPage({
  params,
}: {
  params: Promise<{ id: string }>;
}) {
  const resolvedParams = use(params);
  const runId = resolvedParams.id;
  const { user } = useStaff();

  const [showDiagnostics, setShowDiagnostics] = useState(false);

  const isFailedRun = runId === "run-9840";

  const steps = [
    {
      name: "1. Inbound Event Captured",
      desc: "Received webhook payload and completed signature validation.",
      duration: "42ms",
      status: "verified" as const,
    },
    {
      name: "2. Domain Validation & Deduplication",
      desc: "Resolved enquiry reference and confirmed active ownership.",
      duration: "110ms",
      status: "verified" as const,
    },
    {
      name: "3. Source Evidence Retrieval",
      desc: "Matched document metadata and verified encryption boundary.",
      duration: "230ms",
      status: "verified" as const,
    },
    {
      name: "4. Execution & File Sync",
      desc: isFailedRun
        ? "SharePoint OAuth token expired during chunked upload. Retry queued."
        : "Completed extraction and generated verified checksum.",
      duration: isFailedRun ? "3800ms" : "890ms",
      status: isFailedRun ? ("failed" as const) : ("verified" as const),
    },
    {
      name: "5. CRM Audit Event Recorded",
      desc: isFailedRun
        ? "Flagged provider failure in review queue (Scenario N)."
        : "Updated enquiry status and recorded actor attribution in audit trail.",
      duration: "55ms",
      status: "verified" as const,
    },
  ];

  return (
    <div className="max-w-4xl mx-auto p-6 space-y-6">
      {/* Top breadcrumb */}
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-3">
          <Link
            href="/settings/automation"
            className="text-xs px-2.5 py-1.5 rounded border bg-white hover:bg-slate-50 text-slate-700 font-medium flex items-center gap-1.5"
            style={{ borderColor: "var(--color-border)" }}
          >
            <Icon name="arrow" className="w-3.5 h-3.5 rotate-180" />
            Automation
          </Link>
          <div className="h-4 w-px bg-slate-200" />
          <span className="text-xs text-slate-400">Execution Trace: {runId}</span>
        </div>

        <StatusBadge
          status={isFailedRun ? "failed" : "verified"}
          label={isFailedRun ? "Execution Failed" : "Execution Completed"}
        />
      </div>

      {/* Summary card */}
      <div className="bg-white rounded border shadow-sm p-6" style={{ borderColor: "var(--color-border)" }}>
        <h1 className="text-lg font-semibold text-slate-900">
          Workflow Execution Trace &bull; {runId}
        </h1>
        <div className="text-xs text-slate-500 mt-1 flex items-center gap-3">
          <span>Target Enquiry: <strong>{isFailedRun ? "ALD-2026-0014" : "ALD-2026-0003"}</strong></span>
          <span>&bull;</span>
          <span>Executed: <strong>{dateTime(new Date(Date.now() - 45 * 60000).toISOString())}</strong></span>
          <span>&bull;</span>
          <span>Total Latency: <strong>{isFailedRun ? "4.2s" : "1.4s"}</strong></span>
        </div>

        {/* Steps timeline */}
        <div className="mt-8 space-y-4">
          <h2 className="text-xs font-semibold uppercase tracking-wider text-slate-500">
            Pipeline Steps Executed
          </h2>

          <div className="space-y-3">
            {steps.map((step, idx) => (
              <div
                key={idx}
                className="p-4 rounded border bg-slate-50 flex items-start justify-between"
                style={{ borderColor: "var(--color-border)" }}
              >
                <div>
                  <div className="flex items-center gap-2 mb-1">
                    <span className="text-xs font-semibold text-slate-900">{step.name}</span>
                    <StatusBadge status={step.status} label={step.status === "verified" ? "Success" : "Failed"} />
                  </div>
                  <p className="text-xs text-slate-600">{step.desc}</p>
                </div>
                <span className="font-mono text-xs text-slate-400 ml-4 flex-shrink-0">{step.duration}</span>
              </div>
            ))}
          </div>
        </div>

        {/* Collapsed Diagnostics Section */}
        <div className="mt-8 pt-6 border-t" style={{ borderColor: "var(--color-border)" }}>
          <button
            onClick={() => setShowDiagnostics(!showDiagnostics)}
            className="text-xs font-medium text-slate-600 hover:text-slate-900 flex items-center gap-1.5"
          >
            <Icon name="link" className="w-3.5 h-3.5 text-blue-600" />
            {showDiagnostics ? "Hide Restricted Technical Diagnostics" : "Show Restricted Technical Diagnostics"}
          </button>

          {showDiagnostics && (
            <div className="mt-4 p-4 bg-slate-900 text-slate-100 rounded text-xs font-mono overflow-x-auto space-y-2">
              <p className="text-slate-400">// Diagnostic Environment: Isolated Presentation Sandbox</p>
              <p>Correlation ID: b93e0617-0ab6-4ba5-bb4b-6f9bf028f8bb</p>
              <p>Actor: System Supervisor Agent (idempotent write)</p>
              <p>State Machine: LangGraph deterministic routing</p>
              {isFailedRun && (
                <p className="text-red-400">
                  Exception: ProviderError(SharePoint 401 Unauthorized: token_expired, action="queued_for_retry")
                </p>
              )}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
