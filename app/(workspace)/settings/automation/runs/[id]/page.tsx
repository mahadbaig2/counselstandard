"use client";

import { use } from "react";
import Link from "next/link";
import { dateTime } from "@/app/lib/crm";
import { StatusBadge } from "@/app/components/ui/status-badge";
import { Icon } from "@/app/components/ui";
import { AUTOMATION_RUNS } from "../../sample-runs";

interface RunStep {
  name: string;
  desc: string;
  duration: string;
  status: "verified" | "failed";
}

const RUN_STEPS_BY_ID: Record<string, { steps: RunStep[]; diagnostics: string[] }> = {
  "run-9842": {
    steps: [
      {
        name: "1. Document upload received",
        desc: "Validated PDF upload (Shareholders_Agreement_Extract_Executed.pdf) for DEMO-ENQ-0003.",
        duration: "45ms",
        status: "verified",
      },
      {
        name: "2. Text extraction",
        desc: "Extracted 2 pages of machine-readable text including Clause 14.2 drag-along provisions.",
        duration: "980ms",
        status: "verified",
      },
      {
        name: "3. Enquiry timeline updated",
        desc: "Attached extracted text and queued preliminary document reading.",
        duration: "375ms",
        status: "verified",
      },
    ],
    diagnostics: [
      "Run ID: run-9842",
      "Workflow: wf-ocr (Document text extraction)",
      "Enquiry: enq-demo-0003 (DEMO-ENQ-0003)",
      "Document: doc-demo-001 (Shareholders_Agreement_Extract_Executed.pdf)",
    ],
  },
  "run-9841": {
    steps: [
      {
        name: "1. Inbound WhatsApp message received",
        desc: "Captured message from Sarah Jenkins (+44 7700 900214).",
        duration: "38ms",
        status: "verified",
      },
      {
        name: "2. Contact matching",
        desc: "Matched existing contact record for Sarah Jenkins without duplicate creation.",
        duration: "310ms",
        status: "verified",
      },
      {
        name: "3. Enquiry updated",
        desc: "Linked message thread to DEMO-ENQ-0002 and notified assigned owner.",
        duration: "452ms",
        status: "verified",
      },
    ],
    diagnostics: [
      "Run ID: run-9841",
      "Workflow: wf-intake (Inbound enquiry capture & contact matching)",
      "Enquiry: enq-demo-0002 (DEMO-ENQ-0002)",
    ],
  },
  "run-9840": {
    steps: [
      {
        name: "1. Filing job started",
        desc: "Prepared matter archive upload for DEMO-ENQ-0014 (Fiona Gallagher).",
        duration: "60ms",
        status: "verified",
      },
      {
        name: "2. Folder resolution",
        desc: "Verified destination folder ExampleFirm / Shared Documents / Matters / DEMO-ENQ-0014.",
        duration: "290ms",
        status: "verified",
      },
      {
        name: "3. SharePoint upload",
        desc: "Upload interrupted during transfer. Queued for retry in the review queue.",
        duration: "3850ms",
        status: "failed",
      },
    ],
    diagnostics: [
      "Run ID: run-9840",
      "Workflow: wf-sharepoint (SharePoint document filing)",
      "Enquiry: enq-demo-0014 (DEMO-ENQ-0014)",
      "Job ID: job-demo-fail-001",
      "Diagnostic: SharePoint Graph API: 504 Gateway Timeout while streaming document chunk (attempt 1/3)",
    ],
  },
  "run-9839": {
    steps: [
      {
        name: "1. Source text loaded",
        desc: "Loaded extracted text for DEMO-ENQ-0001 (David Sterling — Share Purchase Agreement).",
        duration: "80ms",
        status: "verified",
      },
      {
        name: "2. Preliminary reading generated",
        desc: "Prepared structured summary with direct clause citations for solicitor review.",
        duration: "1840ms",
        status: "verified",
      },
      {
        name: "3. Saved to enquiry",
        desc: "Linked preliminary reading to DEMO-ENQ-0001.",
        duration: "180ms",
        status: "verified",
      },
    ],
    diagnostics: [
      "Run ID: run-9839",
      "Workflow: wf-assessment (Preliminary document reading)",
      "Enquiry: enq-demo-0001 (DEMO-ENQ-0001)",
    ],
  },
  "run-9838": {
    steps: [
      {
        name: "1. Stage change detected",
        desc: "Enquiry DEMO-ENQ-0007 (Tariq Al-Mansoor) updated to Meeting Booked.",
        duration: "40ms",
        status: "verified",
      },
      {
        name: "2. Asana task updated",
        desc: "Synced stage, owner (Marcus Thorne), and consultation date to Asana task.",
        duration: "1060ms",
        status: "verified",
      },
    ],
    diagnostics: [
      "Run ID: run-9838",
      "Workflow: wf-asana (Asana task sync)",
      "Enquiry: enq-demo-0007 (DEMO-ENQ-0007)",
    ],
  },
};

export default function AutomationRunDetailPage({
  params,
}: {
  params: Promise<{ id: string }>;
}) {
  const resolvedParams = use(params);
  const runId = resolvedParams.id;

  const run = AUTOMATION_RUNS.find((r) => r.id === runId) || AUTOMATION_RUNS[0];
  const detail = RUN_STEPS_BY_ID[run.id] || RUN_STEPS_BY_ID["run-9842"];
  const isFailedRun = run.status === "failed";

  return (
    <div className="max-w-4xl mx-auto p-6 space-y-6">
      <p className="rounded border border-amber-200 bg-amber-50 p-3 text-sm text-amber-900" role="status">
        Fictional example. This is not a live workflow run or provider receipt.
      </p>
      {/* Top breadcrumb */}
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-3">
          <Link
            href="/settings/automation"
            className="text-xs px-2.5 py-1.5 rounded border border-[#DCE2EA] bg-white hover:bg-[#F8FAFC] text-[#172334] font-medium flex items-center gap-1.5"
          >
            <Icon name="arrow" className="w-3.5 h-3.5 rotate-180" />
            Automation
          </Link>
          <div className="h-4 w-px bg-[#DCE2EA]" />
          <span className="text-xs text-[#526174]">Run {run.id}</span>
        </div>

        <StatusBadge
          status={isFailedRun ? "failed" : "verified"}
          label={isFailedRun ? "Example: interrupted" : "Example: completed"}
        />
      </div>

      {/* Summary card */}
      <div className="bg-white rounded border border-[#DCE2EA] shadow-2xs p-6">
        <div className="flex items-start justify-between gap-4">
          <div>
            <span className="text-[11px] font-semibold uppercase tracking-wider text-[#1648D8] block mb-1">
              {run.workflow}
            </span>
            <h1 className="text-lg font-semibold text-[#172334]">
              {run.summary}
            </h1>
          </div>
          <Link
            href={`/enquiries/${run.enquiry_id}`}
            className="px-3 py-1.5 rounded border border-[#DCE2EA] bg-[#F8FAFC] hover:bg-slate-100 text-xs font-semibold text-[#1648D8] whitespace-nowrap"
          >
            Open enquiry ({run.reference}) →
          </Link>
        </div>

        <div className="text-xs text-[#526174] mt-3 flex flex-wrap items-center gap-3">
          <span>Enquiry: <strong className="text-[#172334]">{run.reference} ({run.client_name})</strong></span>
          <span>·</span>
          <span>Example timestamp: <strong className="text-[#172334]">{dateTime(run.timestamp)}</strong></span>
          <span>·</span>
          <span>Duration: <strong className="text-[#172334]">{run.duration}</strong></span>
        </div>

        {/* Steps timeline */}
        <div className="mt-6 pt-6 border-t border-[#DCE2EA] space-y-3">
          <h2 className="text-xs font-semibold uppercase tracking-wider text-[#526174]">
            Run steps
          </h2>

          <div className="space-y-2.5">
            {detail.steps.map((step, idx) => (
              <div
                key={idx}
                className="p-4 rounded border border-[#DCE2EA] bg-[#F8FAFC] flex items-start justify-between"
              >
                <div>
                  <div className="flex items-center gap-2 mb-1">
                    <span className="text-xs font-semibold text-[#172334]">{step.name}</span>
                    <StatusBadge
                      status={step.status}
                      label={step.status === "verified" ? "Example: completed" : "Example: interrupted"}
                    />
                  </div>
                  <p className="text-xs text-[#526174]">{step.desc}</p>
                </div>
                <span className="font-mono text-xs text-[#526174] ml-4 flex-shrink-0">{step.duration}</span>
              </div>
            ))}
          </div>
        </div>

        {/* Collapsed Technical Details */}
        <details className="mt-6 pt-4 border-t border-[#DCE2EA] text-xs text-[#526174]">
          <summary className="cursor-pointer font-semibold hover:text-[#172334] select-none">
            Technical details
          </summary>
          <div className="mt-3 p-3.5 bg-[#F8FAFC] border border-[#DCE2EA] rounded font-mono text-[11px] text-[#172334] space-y-1">
            {detail.diagnostics.map((line, idx) => (
              <div key={idx}>{line}</div>
            ))}
          </div>
        </details>
      </div>
    </div>
  );
}
