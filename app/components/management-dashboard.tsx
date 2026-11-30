"use client";

import { useEffect, useState } from "react";
import { Badge, Button, Icon } from "./ui";
import { dateTime, label, request, type Enquiry, type Health } from "../lib/crm";

type Metrics = { counts: Record<string, number>; rates: Record<string, number | null> };
export type AgentOverview = {
  open_conversations: number; pending_approvals: number; failed_events: number; failed_jobs: number;
  agents_enabled: boolean; meta_outbound_enabled: boolean; auto_reply_enabled?: boolean;
  capabilities?: Record<string, boolean>;
  specialists?: { name: string; enabled: boolean }[];
};
type Approval = { id: string; draft: string; requested_at: string };

export function ManagementDashboard({ userId, revision, health, canViewMetrics, canApprove, onQueue, onAgents, onOpen }: {
  userId: string; revision: number; health: Health | null; canViewMetrics: boolean; canApprove: boolean;
  onQueue: () => void; onAgents: () => void; onOpen: (enquiry: Enquiry) => void;
}) {
  const [pilot, setPilot] = useState(true);
  const [metrics, setMetrics] = useState<Metrics | null>(null);
  const [overview, setOverview] = useState<AgentOverview | null>(null);
  const [records, setRecords] = useState<Enquiry[]>([]);
  const [approvals, setApprovals] = useState<Approval[]>([]);
  const [errors, setErrors] = useState<string[]>([]);
  const [loading, setLoading] = useState(true);
  const [checkedAt, setCheckedAt] = useState(0);
  useEffect(() => {
    const controller = new AbortController();
    async function load() {
      const result = await Promise.allSettled([
        canViewMetrics ? request<Metrics>(`/api/metrics/intake?is_test=${pilot}`, userId, { signal: controller.signal }) : Promise.resolve(null),
        canViewMetrics ? request<AgentOverview>("/api/agent-control/overview", userId, { signal: controller.signal }) : Promise.resolve(null),
        request<Enquiry[]>("/api/enquiries?limit=100", userId, { signal: controller.signal }),
        canApprove ? request<Approval[]>("/api/agent-control/approvals", userId, { signal: controller.signal }) : Promise.resolve([]),
      ]);
      if (controller.signal.aborted) return;
      setMetrics(result[0].status === "fulfilled" ? result[0].value : null);
      setOverview(result[1].status === "fulfilled" ? result[1].value : null);
      setRecords(result[2].status === "fulfilled" ? result[2].value : []);
      setApprovals(result[3].status === "fulfilled" ? result[3].value : []);
      setErrors(result.flatMap((item, i) => item.status === "rejected" ? [["Intake metrics", "Agent status", "Enquiries", "Approvals"][i]] : []));
      setLoading(false);
      setCheckedAt(Date.now());
    }
    void load();
    const timer = setInterval(load, 30000);
    return () => { controller.abort(); clearInterval(timer); };
  }, [userId, revision, pilot, canViewMetrics, canApprove]);

  const urgent = records.filter((item) => item.is_test === pilot && item.stage !== "closed" &&
    (item.priority === "urgent" || !item.owner_id || (item.next_action_due && new Date(/(?:Z|[+-]\d{2}:\d{2})$/.test(item.next_action_due) ? item.next_action_due : `${item.next_action_due}Z`).getTime() < checkedAt)));
  const cards = [
    { tag: "Inbound triage", title: "Enquiries received", key: "total", note: "Unique CRM enquiries. Duplicate provider events are excluded." },
    { tag: "Engagement", title: "Contacted leads", key: "contacted", note: "A personal contact attempt is recorded against the enquiry." },
    { tag: "Qualification", title: "Qualified for meeting", key: "qualified", note: "Ready for consultation. Qualification is not a legal opinion." },
    { tag: "Consultations", title: "Meetings held", key: "held", note: "Recorded meeting outcomes, separate from booking counts." },
  ];
  return <div className="management-dashboard">
    <div className="dashboard-toolbar">
      <span className="eyebrow">Management dashboard · All time</span>
      <div className="cohort-switch" aria-label="Reporting cohort">
        <button aria-pressed={pilot} onClick={() => { setPilot(true); setMetrics(null); }}>Pilot data</button>
        <button aria-pressed={!pilot} onClick={() => { setPilot(false); setMetrics(null); }}>Live data</button>
      </div>
    </div>
    <div className="scope-notice"><Icon name="check" /><div><h2>Operational scope & supervision</h2>
      <p>{pilot ? "Synthetic enquiries are shown separately from live business results. " : "Only live enquiries contribute to these business figures. "}
      {overview?.auto_reply_enabled ? "Routine enquiries receive automatic replies; unknown answers and legal advice go to staff. " : "Automatic replies are not confirmed active. "}Asana writes use the authorised project; SharePoint filing {overview?.capabilities?.sharepoint_sync ? "is enabled" : "is not active"}.</p></div><Badge>{overview?.capabilities?.public_whatsapp_intake ? "Public WhatsApp intake enabled" : "Pilot only - public intake off"}</Badge></div>
    {errors.length > 0 && <p role="alert" className="notice notice-error">Unavailable: {errors.join(", ")}. Refresh to try again; no estimated figures are shown.</p>}
    <div className="section-caption"><h2>Executive overview</h2><span>{pilot ? "Synthetic pilot" : "Live enquiries"} · refreshes every 30 seconds</span></div>
    {canViewMetrics ? <div className="executive-metrics">{cards.map((card) => <article key={card.key} className="executive-card">
      <span className="eyebrow">{card.tag}</span><strong>{metrics?.counts[card.key] ?? "—"}</strong><h3>{card.title}</h3><p>{card.note}</p>
    </article>)}</div> : <p className="counsel-panel">Business reporting is available to authorised management. Your enquiry queue remains available below.</p>}
    <div className="dashboard-columns"><div className="dashboard-primary">
      <section className="dashboard-panel"><div className="panel-heading"><h2>Critical action & overdue queue</h2><Badge tone="warning">{loading ? "Loading" : `${urgent.length} in view`}</Badge></div>
        <div className="table-scroll"><table><thead><tr><th>Enquiry / contact</th><th>Next action & owner</th><th>Status</th></tr></thead><tbody>
          {urgent.slice(0, 5).map((item) => <tr key={item.id}><td><button className="record-link" onClick={() => onOpen(item)}>{item.contact_name}</button><span className="cell-meta">{item.display_id}</span></td>
            <td>{item.next_action || "Set the next action"}<span className="cell-meta">{item.owner_name || "Unassigned"}</span></td><td><Badge tone={item.priority === "urgent" ? "error" : "warning"}>{item.priority === "urgent" ? "Urgent review" : !item.owner_id ? "Needs owner" : "Overdue"}</Badge></td></tr>)}
          {!loading && urgent.length === 0 && !errors.includes("Enquiries") && <tr><td colSpan={3}>No urgent or overdue items in the loaded cohort.</td></tr>}
        </tbody></table></div><div className="dashboard-panel-foot"><span>Latest 100 enquiries · {pilot ? "pilot" : "live"} cohort</span><Button variant="quiet" onClick={onQueue}>View intake queue <Icon name="arrow" /></Button></div>
      </section>
      <section className="dashboard-panel padded"><h2>Integration boundaries</h2><p className="cell-meta">Configuration status. Provider delivery is tracked separately.</p>
        {[
          ["Meta WhatsApp", "Direct signed inbound callback on Railway", overview?.capabilities?.meta_inbound],
          ["Asana task sync", "Composio · authorised test project only", overview?.capabilities?.asana_sync],
          ["SharePoint documents", "Composio · filing requires an approved destination", overview?.capabilities?.sharepoint_sync],
          ["LangGraph specialists", "Routine replies, evidence-based answers and staff escalation", overview?.agents_enabled],
        ].map(([name, note, enabled]) => <div className="boundary-row" key={String(name)}><div><strong>{name}</strong><p>{note}</p></div><Badge tone={enabled === true ? "success" : "neutral"}>{enabled === undefined ? "Unknown" : enabled ? "Enabled" : "Inactive"}</Badge></div>)}
      </section>
    </div><div className="dashboard-secondary">
      <section className="dashboard-panel padded"><div className="section-caption"><h2>Supervisor approvals</h2><Badge tone="brand">{overview?.pending_approvals ?? "—"} pending</Badge></div>
        {!canApprove ? <p>Management reviews outgoing drafts.</p> : approvals.length === 0 ? <p className="empty-copy">{loading ? "Loading approvals…" : errors.includes("Approvals") ? "Approvals unavailable." : "No drafts awaiting review."}</p> : approvals.slice(0, 3).map((item) => <article className="approval-preview" key={item.id}><span className="eyebrow">Internal draft · Not sent</span><p>{item.draft}</p><small>{dateTime(item.requested_at)}</small><Button onClick={onAgents}>Review draft <Icon name="arrow" /></Button></article>)}
      </section>
      <section className="dashboard-panel padded"><h2>Diagnostics & pulse</h2><dl className="diagnostic-list">
        <div><dt>CRM database</dt><dd>{health?.database.status || "Not verified"}</dd></div>
        <div><dt>Conversation memory</dt><dd>{overview?.capabilities?.checkpoints ? "Persistent" : "Inactive / unknown"}</dd></div>
        <div><dt>Document OCR</dt><dd>{overview?.capabilities?.baidu_ocr ? "Baidu" : overview?.capabilities?.cpu_ocr ? "CPU enabled" : "Inactive / unknown"}</dd></div>
        <div><dt>Items needing review</dt><dd>{overview ? overview.failed_events + overview.failed_jobs : "—"}</dd></div>
        <div><dt>Approved outbound</dt><dd>{overview ? overview.meta_outbound_enabled ? "Enabled" : "Disabled" : "Unknown"}</dd></div>
      </dl><Button variant="quiet" onClick={onAgents}>Open agent control <Icon name="arrow" /></Button></section>
      {overview?.specialists && <section className="dashboard-panel padded"><h2>Specialist availability</h2><div className="specialist-list">{overview.specialists.map((item) => <div key={item.name}><span>{label(item.name)}</span><Badge tone={item.enabled ? "success" : "neutral"}>{item.enabled ? "Ready" : "Off"}</Badge></div>)}</div></section>}
    </div></div>
  </div>;
}
