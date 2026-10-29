"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { useStaff } from "@/app/components/staff-gate";
import { request, dateTime } from "@/app/lib/crm";
import { StatusBadge } from "@/app/components/ui/status-badge";
import { Icon } from "@/app/components/ui";

interface Workflow {
  id: string;
  name: string;
  description: string;
  category: string;
  status: "active" | "healthy" | "paused";
  last_run: string;
  success_rate: string;
}

const workflows: Workflow[] = [
  {
    id: "wf-intake",
    name: "Inbound Enquiry Capture & Contact Deduplication",
    description: "Captures web submissions and WhatsApp messages, resolves contact phone/email without unsafe merges, and sets initial stage.",
    category: "Intake",
    status: "active",
    last_run: new Date(Date.now() - 15 * 60000).toISOString(),
    success_rate: "100%",
  },
  {
    id: "wf-ocr",
    name: "Document OCR & Native PDF Extraction",
    description: "Extracts machine-readable text from uploaded PDF/scans; preserves raw file if scan is corrupted or unreadable.",
    category: "Documents",
    status: "active",
    last_run: new Date(Date.now() - 42 * 60000).toISOString(),
    success_rate: "98.4%",
  },
  {
    id: "wf-assessment",
    name: "Source-Bound Preliminary Document Assessment",
    description: "Generates quote-backed internal assessments and client summaries strictly tied to verifiable documentary evidence.",
    category: "Documents",
    status: "active",
    last_run: new Date(Date.now() - 65 * 60000).toISOString(),
    success_rate: "99.1%",
  },
  {
    id: "wf-asana",
    name: "Asana Task Synchronization",
    description: "Projects canonical CRM owner, stage, next action, and document links onto the firm's Asana legal project board.",
    category: "Integrations",
    status: "active",
    last_run: new Date(Date.now() - 8 * 60000).toISOString(),
    success_rate: "99.8%",
  },
  {
    id: "wf-sharepoint",
    name: "SharePoint Archival & SHA-256 Verification",
    description: "Uploads binary client files to designated matter document libraries and confirms readback checksums.",
    category: "Integrations",
    status: "active",
    last_run: new Date(Date.now() - 12 * 60000).toISOString(),
    success_rate: "97.5%",
  },
];

const mockRuns = [
  { id: "run-9842", workflow: "Document OCR & Native PDF Extraction", reference: "ALD-2026-0003", status: "completed", duration: "1.4s", timestamp: new Date(Date.now() - 42 * 60000).toISOString() },
  { id: "run-9841", workflow: "Inbound Enquiry Capture & Contact Deduplication", reference: "ALD-2026-0002", status: "completed", duration: "0.8s", timestamp: new Date(Date.now() - 55 * 60000).toISOString() },
  { id: "run-9840", workflow: "SharePoint Archival & SHA-256 Verification", reference: "ALD-2026-0014", status: "failed", duration: "4.2s", timestamp: new Date(Date.now() - 110 * 60000).toISOString() },
  { id: "run-9839", workflow: "Source-Bound Preliminary Document Assessment", reference: "ALD-2026-0001", status: "completed", duration: "2.1s", timestamp: new Date(Date.now() - 140 * 60000).toISOString() },
  { id: "run-9838", workflow: "Asana Task Synchronization", reference: "ALD-2026-0007", status: "completed", duration: "1.1s", timestamp: new Date(Date.now() - 180 * 60000).toISOString() },
];

export default function AutomationSettingsPage() {
  const { user } = useStaff();

  return (
    <div className="max-w-6xl mx-auto p-6 space-y-6">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-xl font-semibold text-slate-900">Automation Workflows</h1>
          <p className="text-xs text-slate-500 mt-1">
            Deterministic background workflows supervising intake, document analysis, task synchronization, and storage.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <span className="text-xs px-2.5 py-1 rounded bg-emerald-50 text-emerald-700 font-medium border border-emerald-200 flex items-center gap-1.5">
            <span className="w-2 h-2 rounded-full bg-emerald-500" />
            5 Workflows Operational
          </span>
        </div>
      </div>

      {/* Named Workflows Cards */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        {workflows.map((wf) => (
          <div
            key={wf.id}
            className="bg-white rounded border p-5 shadow-sm space-y-3 flex flex-col justify-between"
            style={{ borderColor: "var(--color-border)" }}
          >
            <div>
              <div className="flex items-center justify-between mb-2">
                <span className="text-[11px] font-semibold text-blue-600 uppercase tracking-wider">
                  {wf.category}
                </span>
                <StatusBadge status="verified" label="Active" />
              </div>
              <h3 className="text-sm font-semibold text-slate-900">{wf.name}</h3>
              <p className="text-xs text-slate-600 mt-1 leading-relaxed">{wf.description}</p>
            </div>

            <div className="pt-3 border-t flex items-center justify-between text-xs text-slate-400" style={{ borderColor: "var(--color-border)" }}>
              <span>Last Run: {dateTime(wf.last_run)}</span>
              <span className="font-medium text-slate-600">Success: {wf.success_rate}</span>
            </div>
          </div>
        ))}
      </div>

      {/* Recent Automation Executions Table */}
      <div className="bg-white rounded border shadow-sm overflow-hidden" style={{ borderColor: "var(--color-border)" }}>
        <div className="px-6 py-4 border-b flex items-center justify-between" style={{ borderColor: "var(--color-border)" }}>
          <div>
            <h2 className="text-sm font-semibold text-slate-900">Recent Workflow Executions</h2>
            <p className="text-xs text-slate-500 mt-0.5">
              Auditable execution traces of pipeline triggers, retry attempts, and provider sync outcomes.
            </p>
          </div>
        </div>

        <table className="w-full text-left text-xs">
          <thead>
            <tr className="bg-slate-50/70 border-b text-slate-500 font-medium" style={{ borderColor: "var(--color-border)" }}>
              <th className="py-2.5 px-6">Run ID</th>
              <th className="py-2.5 px-4">Workflow</th>
              <th className="py-2.5 px-4">Enquiry Reference</th>
              <th className="py-2.5 px-4">Status</th>
              <th className="py-2.5 px-4">Latency</th>
              <th className="py-2.5 px-6 text-right">Timestamp</th>
            </tr>
          </thead>
          <tbody className="divide-y" style={{ borderColor: "var(--color-border)" }}>
            {mockRuns.map((r) => (
              <tr key={r.id} className="hover:bg-slate-50 transition-colors">
                <td className="py-3 px-6 font-mono font-medium text-blue-600">
                  <Link href={`/settings/automation/runs/${r.id}`} className="hover:underline">
                    {r.id}
                  </Link>
                </td>
                <td className="py-3 px-4 font-medium text-slate-800">{r.workflow}</td>
                <td className="py-3 px-4 font-mono text-slate-600">{r.reference}</td>
                <td className="py-3 px-4">
                  <StatusBadge
                    status={r.status === "completed" ? "verified" : "failed"}
                    label={r.status === "completed" ? "Completed" : "Failed / Review"}
                  />
                </td>
                <td className="py-3 px-4 font-mono text-slate-500">{r.duration}</td>
                <td className="py-3 px-6 text-right text-slate-400">{dateTime(r.timestamp)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
