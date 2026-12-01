"use client";

import Link from "next/link";
import { useState } from "react";
import { StatCard } from "../../components/ui/stat-card";

type DemoCase = {
  id: string;
  reference: string;
  client: string;
  service: string;
  stage: "New" | "Triage" | "Document Collection" | "Ready for Review" | "Matter Open";
  priority: "Urgent" | "High" | "Normal";
  owner: string;
  due: string;
  overdue?: boolean;
  summary: string;
  facts: { kind: "Client stated" | "Document says" | "Staff verified" | "Unknown"; text: string; source: string }[];
  documents: { name: string; status: string; version: string }[];
  messages: { sender: string; time: string; body: string }[];
  draftFollowUp?: string;
  matterRef?: string;
};

const DEMO_CASES: DemoCase[] = [
  {
    id: "demo-1",
    reference: "ALDER-2026-014",
    client: "Elena Rostova",
    service: "Spouse Visa Refusal Appeal",
    stage: "Ready for Review",
    priority: "Urgent",
    owner: "A. Kapoor (Senior Solicitor)",
    due: "Overdue by 1 day",
    overdue: true,
    summary: "Entry clearance refused under Appendix FM financial requirement; 28-day appeal window active.",
    facts: [
      { kind: "Client stated", text: "Sponsor changed employer in August 2026.", source: "WhatsApp inbound · 29 Nov" },
      { kind: "Document says", text: "Refusal notice cites missing 6-month payslips under Category A.", source: "HO_Refusal_Notice.pdf · p.2" },
      { kind: "Staff verified", text: "Appeal deadline confirmed as 14 Dec 2026.", source: "Staff check · M. Patel" },
      { kind: "Unknown", text: "Whether Category B variable income threshold is met across 12 months.", source: "Pending P60 upload" },
    ],
    documents: [
      { name: "HO_Refusal_Notice.pdf", status: "Clean · Extracted", version: "v1" },
      { name: "Sponsor_Payslips_May_Oct.pdf", status: "Clean · Extracted", version: "v2" },
      { name: "Sponsor_P60_2025_26.pdf", status: "Requested", version: "—" },
    ],
    messages: [
      { sender: "Elena Rostova (WhatsApp)", time: "29 Nov, 10:14", body: "We received a refusal letter yesterday. My husband changed jobs in August." },
      { sender: "M. Patel (Caseworker)", time: "29 Nov, 11:02", body: "Thank you Elena. Please upload the full refusal notice and 12 months of payslips." },
    ],
    draftFollowUp: "Dear Elena, thank you for uploading the refusal notice and payslips. Before we finalize the grounds of appeal under Appendix FM Category B, please send your sponsor's 2025/26 P60 and employment contract.",
  },
  {
    id: "demo-2",
    reference: "ALDER-2026-019",
    client: "Julian Vance",
    service: "Skilled Worker CoS & Visa",
    stage: "Document Collection",
    priority: "High",
    owner: "Unassigned",
    due: "Due tomorrow",
    summary: "Software engineer relocating to London; employer holds A-rated sponsor licence.",
    facts: [
      { kind: "Client stated", text: "Target start date is 15 Jan 2027.", source: "Website intake · 30 Nov" },
      { kind: "Document says", text: "Passport valid until Oct 2031.", source: "Passport_Bio_Page.png" },
      { kind: "Unknown", text: "SOC 2020 going-rate salary confirmation from HR.", source: "Awaiting sponsor letter" },
    ],
    documents: [
      { name: "Passport_Bio_Page.png", status: "Clean · Extracted", version: "v1" },
    ],
    messages: [
      { sender: "Website Intake", time: "30 Nov, 09:20", body: "Consent recorded. Skilled Worker visa enquiry submitted for Northbridge Tech Ltd." },
    ],
  },
  {
    id: "demo-3",
    reference: "ALDER-2026-008",
    client: "Northbridge Tech Ltd",
    service: "Sponsor Licence Compliance Audit",
    stage: "Matter Open",
    priority: "Normal",
    owner: "A. Kapoor (Senior Solicitor)",
    due: "Scheduled 10 Dec",
    summary: "Converted to active matter after conflict check and signed engagement letter.",
    facts: [
      { kind: "Staff verified", text: "Conflict check cleared and engagement letter signed.", source: "Matter handoff · 28 Nov" },
      { kind: "Document says", text: "14 sponsored workers listed on SMS export.", source: "SMS_Worker_Roster.pdf" },
    ],
    documents: [
      { name: "SMS_Worker_Roster.pdf", status: "Clean · Extracted", version: "v1" },
      { name: "Signed_Engagement_Letter.pdf", status: "Clean · Restricted", version: "v1" },
    ],
    messages: [
      { sender: "HR Director", time: "28 Nov, 14:40", body: "Signed engagement letter attached. Ready for mock audit schedule." },
    ],
    matterRef: "MAT-2026-008",
  },
];

export default function DemoWorkspacePage() {
  const [selectedId, setSelectedId] = useState(DEMO_CASES[0].id);
  const [tab, setTab] = useState<"brief" | "documents" | "conversation">("brief");
  const [approvedIds, setApprovedIds] = useState<Record<string, boolean>>({});
  const activeCase = DEMO_CASES.find((c) => c.id === selectedId) ?? DEMO_CASES[0];

  return (
    <div className="min-h-screen bg-[#F8FAFC] text-[#172334]">
      <div className="border-b border-amber-300 bg-amber-50 px-6 py-2.5 text-xs font-medium text-amber-900 flex flex-wrap items-center justify-between gap-2">
        <span>
          <strong>DEMO WORKSPACE · Synthetic Data Only.</strong> Isolated from live firm workspaces, providers, and client records.
        </span>
        <Link href="/workspaces" className="font-semibold underline">
          Return to your firm workspaces →
        </Link>
      </div>

      <header className="border-b border-[#DCE2EA] bg-white px-6 py-4">
        <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-3">
          <div>
            <p className="text-[11px] font-semibold uppercase tracking-wider text-[#526174]">Counsel Standard · Demo Firm</p>
            <h1 className="text-xl font-semibold text-[#172334]">Alder Legal (Demo Workspace)</h1>
          </div>
          <Link
            href="/workspaces"
            className="rounded-md border border-[#DCE2EA] bg-white px-3 py-1.5 text-xs font-semibold text-[#172334] hover:bg-slate-50"
          >
            Switch to live firm
          </Link>
        </div>
      </header>

      <main className="mx-auto max-w-7xl space-y-6 p-6">
        <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
          <StatCard title="Active enquiries" value={3} subtitle="1 urgent appeal" badge={{ text: "Demo", variant: "neutral" }} />
          <StatCard title="Overdue work" value={1} subtitle="ALDER-2026-014" badge={{ text: "Action due", variant: "error" }} />
          <StatCard title="Pending drafts" value={approvedIds[DEMO_CASES[0].id] ? 0 : 1} subtitle="Awaiting lawyer sign-off" badge={{ text: "Review", variant: "attention" }} />
          <StatCard title="Open matters" value={1} subtitle="MAT-2026-008" badge={{ text: "Converted", variant: "positive" }} />
        </div>

        <div className="grid gap-6 lg:grid-cols-12">
          <section className="lg:col-span-4 rounded-lg border border-[#DCE2EA] bg-white p-4 space-y-3">
            <h2 className="text-sm font-semibold text-[#172334]">Demo case queue</h2>
            <div className="space-y-2">
              {DEMO_CASES.map((item) => (
                <button
                  key={item.id}
                  type="button"
                  onClick={() => setSelectedId(item.id)}
                  className={`w-full rounded-lg border p-3 text-left transition ${
                    item.id === activeCase.id
                      ? "border-[#1648D8] bg-[#EDF3FF]"
                      : "border-[#DCE2EA] bg-white hover:bg-slate-50"
                  }`}
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-xs font-semibold text-[#526174]">{item.reference}</span>
                    <span className={`rounded px-1.5 py-0.5 text-[10px] font-semibold ${
                      item.overdue ? "bg-red-100 text-red-800" : "bg-slate-100 text-slate-700"
                    }`}>
                      {item.stage}
                    </span>
                  </div>
                  <p className="mt-1 text-sm font-semibold text-[#172334]">{item.client}</p>
                  <p className="text-xs text-[#526174]">{item.service}</p>
                </button>
              ))}
            </div>
          </section>

          <section className="lg:col-span-8 rounded-lg border border-[#DCE2EA] bg-white p-6 space-y-5">
            <div className="flex flex-wrap items-start justify-between gap-3 border-b border-[#DCE2EA] pb-4">
              <div>
                <p className="text-xs font-semibold text-[#526174]">{activeCase.reference} · {activeCase.service}</p>
                <h2 className="text-lg font-semibold text-[#172334]">{activeCase.client}</h2>
                <p className="mt-1 text-xs text-[#526174]">Owner: {activeCase.owner} · {activeCase.due}</p>
              </div>
              {activeCase.matterRef && (
                <span className="rounded bg-emerald-50 border border-emerald-200 px-2.5 py-1 text-xs font-semibold text-emerald-800">
                  Matter {activeCase.matterRef}
                </span>
              )}
            </div>

            <div className="flex gap-2 border-b border-[#DCE2EA] pb-2">
              {(["brief", "documents", "conversation"] as const).map((key) => (
                <button
                  key={key}
                  type="button"
                  onClick={() => setTab(key)}
                  className={`rounded px-3 py-1.5 text-xs font-semibold capitalize ${
                    tab === key ? "bg-[#172334] text-white" : "text-[#526174] hover:bg-slate-100"
                  }`}
                >
                  {key === "brief" ? "Case Brief & Review" : key}
                </button>
              ))}
            </div>

            {tab === "brief" && (
              <div className="space-y-4">
                <p className="text-sm text-[#172334]">{activeCase.summary}</p>
                <div className="space-y-2">
                  <h3 className="text-xs font-semibold uppercase tracking-wider text-[#526174]">Source-linked facts</h3>
                  <ul className="space-y-2">
                    {activeCase.facts.map((fact, idx) => (
                      <li key={idx} className="rounded border border-[#DCE2EA] bg-[#F8FAFC] p-3 text-sm">
                        <span className="mr-2 rounded bg-white border border-[#DCE2EA] px-1.5 py-0.5 text-[10px] font-semibold uppercase text-[#526174]">
                          {fact.kind}
                        </span>
                        <span>{fact.text}</span>
                        <p className="mt-1 text-xs text-[#526174]">Source: {fact.source}</p>
                      </li>
                    ))}
                  </ul>
                </div>
                {activeCase.draftFollowUp && (
                  <div className="rounded border border-blue-200 bg-[#EDF3FF] p-4 space-y-2">
                    <div className="flex items-center justify-between">
                      <h3 className="text-xs font-semibold uppercase tracking-wider text-[#1648D8]">Pending follow-up draft</h3>
                      {approvedIds[activeCase.id] ? (
                        <span className="text-xs font-semibold text-emerald-700">Approved (demo)</span>
                      ) : (
                        <button
                          type="button"
                          onClick={() => setApprovedIds((prev) => ({ ...prev, [activeCase.id]: true }))}
                          className="rounded bg-[#1648D8] px-3 py-1 text-xs font-semibold text-white"
                        >
                          Approve draft
                        </button>
                      )}
                    </div>
                    <p className="text-sm text-[#172334]">{activeCase.draftFollowUp}</p>
                  </div>
                )}
              </div>
            )}

            {tab === "documents" && (
              <ul className="divide-y divide-slate-100">
                {activeCase.documents.map((doc) => (
                  <li key={doc.name} className="flex items-center justify-between py-2.5 text-sm">
                    <span className="font-medium text-[#172334]">{doc.name}</span>
                    <span className="text-xs text-[#526174]">{doc.version} · {doc.status}</span>
                  </li>
                ))}
              </ul>
            )}

            {tab === "conversation" && (
              <ul className="space-y-3">
                {activeCase.messages.map((msg, i) => (
                  <li key={i} className="rounded border border-[#DCE2EA] bg-[#F8FAFC] p-3 text-sm">
                    <p className="text-xs font-semibold text-[#526174]">{msg.sender} · {msg.time}</p>
                    <p className="mt-1 text-[#172334]">{msg.body}</p>
                  </li>
                ))}
              </ul>
            )}
          </section>
        </div>
      </main>
    </div>
  );
}
