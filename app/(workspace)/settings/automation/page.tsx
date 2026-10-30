"use client";

import Link from "next/link";
import { dateTime } from "@/app/lib/crm";
import { StatusBadge } from "@/app/components/ui/status-badge";

export interface WorkflowDefinition {
  id: string;
  name: string;
  description: string;
  category: string;
  trigger: string;
  last_run: string;
}

export interface AutomationRunRecord {
  id: string;
  workflow: string;
  reference: string;
  enquiry_id: string;
  client_name: string;
  status: "completed" | "failed";
  duration: string;
  timestamp: string;
  summary: string;
}

export const AUTOMATION_WORKFLOWS: WorkflowDefinition[] = [
  {
    id: "wf-intake",
    name: "Inbound enquiry capture & contact matching",
    description:
      "Captures web form and WhatsApp enquiries, matches existing contacts by phone or email, and sets the initial intake stage.",
    category: "Intake",
    trigger: "Inbound message or form submission",
    last_run: "2026-10-29T13:15:00Z",
  },
  {
    id: "wf-ocr",
    name: "Document text extraction",
    description:
      "Extracts text from uploaded PDFs and scans, and flags low-legibility pages for staff review while keeping the original file intact.",
    category: "Documents",
    trigger: "Document uploaded to enquiry",
    last_run: "2026-10-29T13:40:00Z",
  },
  {
    id: "wf-assessment",
    name: "Preliminary document reading",
    description:
      "Prepares quote-backed preliminary notes and client summaries from extracted document text for solicitor review.",
    category: "Documents",
    trigger: "Text extraction completed",
    last_run: "2026-10-29T12:50:00Z",
  },
  {
    id: "wf-asana",
    name: "Asana task sync",
    description:
      "Keeps enquiry owner, stage, next action, and due dates aligned with the firm's Asana matter board.",
    category: "Integrations",
    trigger: "Enquiry stage or owner updated",
    last_run: "2026-10-29T13:52:00Z",
  },
  {
    id: "wf-sharepoint",
    name: "SharePoint document filing",
    description:
      "Uploads client documents and approved reports to the matter's SharePoint folder and records the filing status.",
    category: "Integrations",
    trigger: "Document verified or report approved",
    last_run: "2026-10-29T12:10:00Z",
  },
];

export const AUTOMATION_RUNS: AutomationRunRecord[] = [
  {
    id: "run-9842",
    workflow: "Document text extraction",
    reference: "ALD-ENQ-0003",
    enquiry_id: "enq-ald-0003",
    client_name: "Marcus Vance",
    status: "completed",
    duration: "1.4s",
    timestamp: "2026-10-29T13:40:00Z",
    summary: "Extracted 2 pages from Shareholders_Agreement_Extract_Executed.pdf.",
  },
  {
    id: "run-9841",
    workflow: "Inbound enquiry capture & contact matching",
    reference: "ALD-ENQ-0002",
    enquiry_id: "enq-ald-0002",
    client_name: "Sarah Jenkins",
    status: "completed",
    duration: "0.8s",
    timestamp: "2026-10-29T13:15:00Z",
    summary: "Matched contact Sarah Jenkins and linked WhatsApp enquiry thread.",
  },
  {
    id: "run-9840",
    workflow: "SharePoint document filing",
    reference: "ALD-ENQ-0014",
    enquiry_id: "enq-ald-0014",
    client_name: "Fiona Gallagher",
    status: "failed",
    duration: "4.2s",
    timestamp: "2026-10-29T12:10:00Z",
    summary: "Upload interrupted. Ready to retry.",
  },
  {
    id: "run-9839",
    workflow: "Preliminary document reading",
    reference: "ALD-ENQ-0001",
    enquiry_id: "enq-ald-0001",
    client_name: "David Sterling",
    status: "completed",
    duration: "2.1s",
    timestamp: "2026-10-29T11:30:00Z",
    summary: "Prepared preliminary reading for Share Purchase Agreement.",
  },
  {
    id: "run-9838",
    workflow: "Asana task sync",
    reference: "ALD-ENQ-0007",
    enquiry_id: "enq-ald-0007",
    client_name: " Tariq Al-Mansoor".trim(),
    status: "completed",
    duration: "1.1s",
    timestamp: "2026-10-29T10:45:00Z",
    summary: "Updated Asana task stage to Meeting Booked.",
  },
];

export default function AutomationSettingsPage() {
  return (
    <div className="max-w-6xl mx-auto p-6 space-y-6">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-xl font-semibold text-[#172334]">Automation</h1>
          <p className="text-xs text-[#526174] mt-1">
            Background workflows for enquiry intake, document processing, task sync, and SharePoint filing.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <span className="text-xs px-2.5 py-1 rounded bg-emerald-50 text-emerald-700 font-medium border border-emerald-200 flex items-center gap-1.5">
            <span className="w-2 h-2 rounded-full bg-emerald-500" />
            {AUTOMATION_WORKFLOWS.length} workflows active
          </span>
        </div>
      </div>

      {/* Named Workflows Cards */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        {AUTOMATION_WORKFLOWS.map((wf) => (
          <div
            key={wf.id}
            className="bg-white rounded border border-[#DCE2EA] p-5 shadow-2xs space-y-3 flex flex-col justify-between"
          >
            <div>
              <div className="flex items-center justify-between mb-2">
                <span className="text-[11px] font-semibold text-[#1648D8] uppercase tracking-wider">
                  {wf.category}
                </span>
                <StatusBadge status="verified" label="Active" />
              </div>
              <h3 className="text-sm font-semibold text-[#172334]">{wf.name}</h3>
              <p className="text-xs text-[#526174] mt-1 leading-relaxed">{wf.description}</p>
            </div>

            <div className="pt-3 border-t border-[#DCE2EA] flex items-center justify-between text-xs text-[#526174]">
              <span>Trigger: <strong className="font-medium text-[#172334]">{wf.trigger}</strong></span>
              <span>Last run: {dateTime(wf.last_run)}</span>
            </div>
          </div>
        ))}
      </div>

      {/* Recent Automation Executions Table */}
      <div className="bg-white rounded border border-[#DCE2EA] shadow-2xs overflow-hidden">
        <div className="px-6 py-4 border-b border-[#DCE2EA] flex items-center justify-between">
          <div>
            <h2 className="text-sm font-semibold text-[#172334]">Recent workflow runs</h2>
            <p className="text-xs text-[#526174] mt-0.5">
              Recent executions across intake, document reading, and external integrations.
            </p>
          </div>
        </div>

        <table className="w-full text-left text-xs">
          <thead>
            <tr className="bg-[#F8FAFC] border-b border-[#DCE2EA] text-[#526174] font-semibold">
              <th className="py-2.5 px-6">Run</th>
              <th className="py-2.5 px-4">Workflow</th>
              <th className="py-2.5 px-4">Enquiry</th>
              <th className="py-2.5 px-4">Outcome</th>
              <th className="py-2.5 px-4">Duration</th>
              <th className="py-2.5 px-6 text-right">Time</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-[#DCE2EA]">
            {AUTOMATION_RUNS.map((r) => (
              <tr key={r.id} className="hover:bg-[#F8FAFC] transition-colors">
                <td className="py-3 px-6 font-mono font-semibold text-[#1648D8]">
                  <Link href={`/settings/automation/runs/${r.id}`} className="hover:underline">
                    {r.id}
                  </Link>
                </td>
                <td className="py-3 px-4">
                  <div className="font-medium text-[#172334]">{r.workflow}</div>
                  <div className="text-[11px] text-[#526174]">{r.summary}</div>
                </td>
                <td className="py-3 px-4">
                  <Link
                    href={`/enquiries/${r.enquiry_id}`}
                    className="font-semibold text-[#1648D8] hover:underline block"
                  >
                    {r.reference}
                  </Link>
                  <span className="text-[11px] text-[#526174]">{r.client_name}</span>
                </td>
                <td className="py-3 px-4">
                  <StatusBadge
                    status={r.status === "completed" ? "verified" : "failed"}
                    label={r.status === "completed" ? "Completed" : "Needs retry"}
                  />
                </td>
                <td className="py-3 px-4 font-mono text-[#526174]">{r.duration}</td>
                <td className="py-3 px-6 text-right text-[#526174] whitespace-nowrap">{dateTime(r.timestamp)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
