"use client";

import Link from "next/link";
import { useEffect, useRef, useState, type FormEvent } from "react";
import { FirmFollowup } from "./firm-followup";
import { FirmAlerts } from "./firm-alerts";
import { FirmDocuments } from "./firm-documents";
import {
  FirmOrganisationsAndMerges,
  type Contact,
  type MergeProposal,
  type Organisation,
} from "./firm-crm-relations";
import { Button } from "../../components/ui";

type ServiceOption = { id: string; code: string; name: string; active: boolean };
type Enquiry = {
  assigned_user_id: string | null;
  due_at: string | null;
  id: string;
  contact_id: string;
  original_request: string;
  next_action: string | null;
  stage: string;
  version: number;
  service_id: string | null;
  priority: "low" | "normal" | "high" | "urgent";
  blocker: string | null;
  awaiting_client: boolean;
  first_response_at: string | null;
  website_submission_id: string | null;
  website_source_url: string | null;
  website_consent_text: string | null;
};
type Matter = {
  id: string;
  enquiry_id: string;
  reference: string;
  evidence_reference: string | null;
  handoff_note: string | null;
  status: string;
};
type TimelineEvent = {
  timestamp: string;
  kind: string;
  action: string;
  actor_id: string;
  record_id: string;
  details: Record<string, unknown>;
};
type Overview = {
  enquiries_by_stage: Record<string, number>;
  new_website_enquiries: number;
  unassigned_enquiries: number;
  overdue_enquiries: number;
  matters_by_status: Record<string, number>;
  median_first_response_seconds?: number | null;
  unanswered_conversations?: number;
  provider_health?: Record<string, string>;
  job_backlog?: Record<string, number>;
  generated_at: string;
};
type Assignee = { id: string; name: string };

const queues = {
  all: "All enquiries",
  mine: "Assigned to me",
  unassigned: "Unassigned / unattended",
  overdue: "Overdue",
  awaiting_client: "Awaiting client",
};
const stages = ["new", "contacted", "qualified", "closed"];
const priorities = ["low", "normal", "high", "urgent"];

function localDateTime(value: string | null) {
  if (!value) return "";
  const date = new Date(value);
  return new Date(date.getTime() - date.getTimezoneOffset() * 60000).toISOString().slice(0, 16);
}

async function workspaceRequest<T>(url: string, init?: RequestInit): Promise<T> {
  const response = await fetch(url, { ...init, cache: "no-store" });
  const payload = await response.json().catch(() => null);
  if (!response.ok) throw new Error(typeof payload?.detail === "string" ? payload.detail : "Unable to complete this request.");
  return payload;
}

export function FirmCrm({ firmId }: { firmId: string }) {
  const base = `/api/firm-workspaces/${encodeURIComponent(firmId)}`;
  const [overview, setOverview] = useState<Overview | null>(null);
  const [contacts, setContacts] = useState<Contact[] | null>(null);
  const [organisations, setOrganisations] = useState<Organisation[]>([]);
  const [proposals, setProposals] = useState<MergeProposal[]>([]);
  const [services, setServices] = useState<ServiceOption[]>([]);
  const [focusedEnquiry, setFocusedEnquiry] = useState<Enquiry | null>(null);
  const [timeline, setTimeline] = useState<TimelineEvent[] | null>(null);
  const focusPanel = useRef<HTMLDivElement>(null);
  const [queue, setQueue] = useState<keyof typeof queues>("all");
  const [enquiries, setEnquiries] = useState<Enquiry[] | null>(null);
  const [matters, setMatters] = useState<Matter[]>([]);
  const [assignees, setAssignees] = useState<Assignee[]>([]);
  const [capabilities, setCapabilities] = useState<string[]>([]);
  const canWriteContacts = capabilities.includes("firm:contacts:write");
  const canWriteEnquiries = capabilities.includes("firm:enquiries:write");
  const canReview = capabilities.includes("firm:approvals:review") || capabilities.includes("firm:settings:write");
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [busy, setBusy] = useState(false);
  const pendingEnquiry = useRef<{ body: string; key: string } | null>(null);

  useEffect(() => {
    const controller = new AbortController();
    void workspaceRequest<Overview>(base + "/overview", { signal: controller.signal })
      .then(data => { if (!controller.signal.aborted) setOverview(data); })
      .catch(() => { if (!controller.signal.aborted) setOverview(null); });
    Promise.all([
      workspaceRequest<Contact[]>(base + "/contacts", { signal: controller.signal }),
      workspaceRequest<Enquiry[]>(base + "/enquiries?queue=" + queue, { signal: controller.signal }),
      workspaceRequest<string[]>(base + "/capabilities", { signal: controller.signal }),
      workspaceRequest<Matter[]>(base + "/matters", { signal: controller.signal }),
      workspaceRequest<Organisation[]>(base + "/organisations", { signal: controller.signal }),
      workspaceRequest<MergeProposal[]>(base + "/contacts/merge-proposals", { signal: controller.signal }),
      workspaceRequest<ServiceOption[]>(base + "/services?active_only=true", { signal: controller.signal }),
    ]).then(async ([contactRows, enquiryRows, permissions, matterRows, orgRows, proposalRows, serviceRows]) => {
      const members = permissions.includes("firm:enquiries:write")
        ? await workspaceRequest<Assignee[]>(base + "/matter-assignees", { signal: controller.signal })
        : [];

      if (!controller.signal.aborted) {
        setContacts(contactRows);
        setEnquiries(enquiryRows);
        setCapabilities(permissions);
        setMatters(matterRows);
        setOrganisations(orgRows);
        setProposals(proposalRows);
        setServices(serviceRows);
        setAssignees(members);
      }
    }).catch((cause) => {
      if (!controller.signal.aborted) setError(cause.message);
    });
    return () => controller.abort();
  }, [base, queue]);

  useEffect(() => {
    if (focusedEnquiry) focusPanel.current?.focus();
  }, [focusedEnquiry]);

  async function openEnquiry(id: string) {
    setError("");
    setTimeline(null);
    try {
      const [detail, events] = await Promise.all([
        workspaceRequest<Enquiry>(base + "/enquiries/" + encodeURIComponent(id)),
        workspaceRequest<TimelineEvent[]>(base + "/enquiries/" + encodeURIComponent(id) + "/timeline"),
      ]);
      setFocusedEnquiry(detail);
      setTimeline(events);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Unable to open enquiry.");
    }
  }

  async function editContact(event: FormEvent<HTMLFormElement>, contact: Contact) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    setBusy(true);
    setError("");
    setNotice("");
    try {
      const updated = await workspaceRequest<Contact>(base + "/contacts/" + encodeURIComponent(contact.id), {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          full_name: form.get("full_name"),
          email: form.get("email") || null,
          phone: form.get("phone") || null,
          organisation_id: form.get("organisation_id") || null,
          preferred_channel: form.get("preferred_channel") || null,
          consent_whatsapp: form.get("consent_whatsapp") === "on",
          consent_email: form.get("consent_email") === "on",
          opted_out: form.get("opted_out") === "on",
          version: contact.version,
        }),
      });
      setContacts(rows => (rows ?? []).map(row => row.id === updated.id ? updated : row));
      setNotice("Contact updated.");
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Unable to update the contact.");
    } finally {
      setBusy(false);
    }
  }

  async function refreshOverview() {
    try {
      setOverview(await workspaceRequest<Overview>(base + "/overview"));
    } catch {
      setOverview(null);
    }
  }

  async function submit(event: FormEvent<HTMLFormElement>, section: "contacts" | "enquiries", item?: Enquiry) {
    event.preventDefault();
    const form = event.currentTarget;
    const raw = new FormData(form);
    const data: Record<string, unknown> = Object.fromEntries(raw);
    if (section === "contacts") {
      data.email = raw.get("email") || null;
      data.phone = raw.get("phone") || null;
      data.organisation_id = raw.get("organisation_id") || null;
      data.preferred_channel = raw.get("preferred_channel") || null;
      data.consent_whatsapp = raw.get("consent_whatsapp") === "on";
      data.consent_email = raw.get("consent_email") === "on";
      data.opted_out = raw.get("opted_out") === "on";
    } else {
      data.next_action = raw.get("next_action") || null;
      data.service_id = raw.get("service_id") || null;
      data.blocker = raw.get("blocker") || null;
      data.awaiting_client = raw.get("awaiting_client") === "on";
      if (item) {
        data.version = item.version;
        data.assigned_user_id = raw.get("assigned_user_id") || null;
        data.due_at = raw.get("due_at") ? new Date(String(raw.get("due_at"))).toISOString() : null;
      }
    }
    const body = JSON.stringify(data);
    const headers = new Headers({ "Content-Type": "application/json" });
    if (section === "enquiries" && !item) {
      if (pendingEnquiry.current?.body !== body) pendingEnquiry.current = { body, key: crypto.randomUUID() };
      headers.set("Idempotency-Key", pendingEnquiry.current.key);
    }
    setError("");
    setNotice("");
    setBusy(true);
    try {
      const url = base + "/" + section + (item ? "/" + encodeURIComponent(item.id) : "");
      if (section === "contacts") {
        const contact = await workspaceRequest<Contact>(url, { method: "POST", headers, body });
        setContacts(rows => [...(rows ?? []), contact]);
      } else {
        const enquiry = await workspaceRequest<Enquiry>(url, { method: item ? "PATCH" : "POST", headers, body });
        setEnquiries(rows => item
          ? (rows ?? []).map(row => row.id === enquiry.id ? enquiry : row)
          : [enquiry, ...(rows ?? []).filter(row => row.id !== enquiry.id)]);
        if (queue !== "all") {
          setEnquiries(await workspaceRequest<Enquiry[]>(base + "/enquiries?queue=" + queue));
        }
        if (!item) pendingEnquiry.current = null;
      }
      if (!item) form.reset();
      setNotice("Saved.");
      if (section === "enquiries") void refreshOverview();
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Unable to save.");
    } finally {
      setBusy(false);
    }
  }

  async function convert(event: FormEvent<HTMLFormElement>, enquiry: Enquiry) {
    event.preventDefault();
    const fields = Object.fromEntries(new FormData(event.currentTarget));
    setBusy(true);
    setError("");
    setNotice("");
    try {
      const matter = await workspaceRequest<Matter>(base + "/enquiries/" + encodeURIComponent(enquiry.id) + "/matter", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          ...fields,
          enquiry_version: enquiry.version,
          evidence_reference: fields.evidence_reference || null,
          handoff_note: fields.handoff_note || null,
        }),
      });
      setMatters(rows => [matter, ...rows.filter(row => row.id !== matter.id)]);
      setNotice("Matter created for review.");
      void refreshOverview();
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Unable to create the matter.");
    } finally {
      setBusy(false);
    }
  }

  async function changeMatterStatus(matter: Matter, status: "open" | "closed") {
    setBusy(true);
    setError("");
    setNotice("");
    try {
      const updated = await workspaceRequest<Matter>(base + "/matters/" + encodeURIComponent(matter.id), {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ status }),
      });
      setMatters(rows => rows.map(row => row.id === updated.id ? updated : row));
      setNotice("Matter status updated.");
      void refreshOverview();
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Unable to update the matter.");
    } finally {
      setBusy(false);
    }
  }

  return <div className="space-y-5">
    {error && <p role="alert">{error}</p>}
    {notice && <p role="status">{notice}</p>}
    {!contacts && !error && <p role="status">Loading CRM records…</p>}
    {overview && <section className="space-y-3 rounded-lg border border-slate-200 bg-white p-5">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h2 className="text-lg font-semibold">Firm overview</h2>
        <Button type="button" onClick={() => void refreshOverview()}>Refresh counts</Button>
      </div>
      <dl className="grid grid-cols-2 gap-3 sm:grid-cols-4">
        <div><dt>New enquiries</dt><dd>{overview.enquiries_by_stage.new}</dd></div>
        <div><dt>New website enquiries</dt><dd>{overview.new_website_enquiries}</dd></div>
        <div><dt>Matters pending review</dt><dd>{overview.matters_by_status.pending_review ?? 0}</dd></div>
        <div><dt>Open matters</dt><dd>{overview.matters_by_status.open ?? 0}</dd></div>
        <div><dt>Unassigned enquiries</dt><dd>{overview.unassigned_enquiries}</dd></div>
        <div><dt>Overdue enquiries</dt><dd>{overview.overdue_enquiries}</dd></div>
        <div><dt>Unanswered WhatsApp</dt><dd>{overview.unanswered_conversations ?? 0}</dd></div>
        <div><dt>Median first response</dt><dd>{overview.median_first_response_seconds != null ? `${Math.round(overview.median_first_response_seconds / 60)}m` : "—"}</dd></div>
      </dl>
      <p className="text-sm">Counts as of <time dateTime={overview.generated_at}>{new Date(overview.generated_at).toLocaleString()}</time></p>
    </section>}
    {canWriteEnquiries && <FirmAlerts firmId={firmId} openEnquiry={id => void openEnquiry(id)} />}
    {focusedEnquiry && <div ref={focusPanel} tabIndex={-1} className="space-y-3 rounded-lg border border-slate-200 bg-white p-5">
      <h2 className="text-lg font-semibold">Enquiry details</h2>
      <p className="whitespace-pre-wrap">{focusedEnquiry.original_request}</p>
      <p className="capitalize">{focusedEnquiry.stage} · Priority: {focusedEnquiry.priority}{focusedEnquiry.awaiting_client ? " · Awaiting client" : ""}</p>
      {focusedEnquiry.blocker && <p>Blocker: {focusedEnquiry.blocker}</p>}
      {focusedEnquiry.next_action && <p>Next action: {focusedEnquiry.next_action}</p>}
      {timeline && <div className="space-y-2 border-t pt-3">
        <h3 className="font-medium">Timeline</h3>
        {timeline.length === 0 ? <p>No timeline activity recorded.</p> : <ul className="divide-y text-sm">
          {timeline.map((event, index) => <li key={`${event.record_id}-${index}`} className="py-1">
            <time dateTime={event.timestamp}>{new Date(event.timestamp).toLocaleString()}</time> · {event.action}
          </li>)}
        </ul>}
      </div>}
      <Button type="button" onClick={() => setFocusedEnquiry(null)}>Close enquiry details</Button>
    </div>}
    {contacts && enquiries && <>
      <div className="grid gap-5 md:grid-cols-2">
        <section className="rounded-lg border border-slate-200 bg-white p-5">
          <h2 className="mb-4 text-lg font-semibold">Contacts</h2>
          {!contacts.length ? <p>No contacts yet.</p> : <ul className="mb-4 divide-y">
            {contacts.map(contact => <li key={contact.id} className="py-2">
              <Link href={`/workspaces/${encodeURIComponent(firmId)}/contacts/${encodeURIComponent(contact.id)}`} className="font-semibold text-[#1648D8] hover:underline">
                {contact.full_name}
              </Link>
              {(contact.email || contact.phone) && <p>{[contact.email, contact.phone].filter(Boolean).join(" · ")}</p>}
              <p className="text-xs text-slate-600">
                {contact.preferred_channel ? `Preferred: ${contact.preferred_channel} · ` : ""}
                {contact.consent_whatsapp ? "WhatsApp consent · " : ""}
                {contact.consent_email ? "Email consent · " : ""}
                {contact.opted_out_at ? "Opted out" : ""}
              </p>
              {canWriteContacts && <details>
                <summary className="cursor-pointer">Edit contact</summary>
                <form key={contact.version} className="space-y-2 pt-2" onSubmit={event => void editContact(event, contact)}>
                  <label className="field">Full name<input name="full_name" defaultValue={contact.full_name} maxLength={255} required /></label>
                  <label className="field">Email<input name="email" type="email" defaultValue={contact.email ?? ""} maxLength={255} /></label>
                  <label className="field">Phone<input name="phone" type="tel" defaultValue={contact.phone ?? ""} maxLength={50} /></label>
                  <label className="field">Organisation<select name="organisation_id" defaultValue={contact.organisation_id ?? ""}>
                    <option value="">None</option>
                    {organisations.map(org => <option key={org.id} value={org.id}>{org.name}</option>)}
                  </select></label>
                  <label className="field">Preferred channel<select name="preferred_channel" defaultValue={contact.preferred_channel ?? ""}>
                    <option value="">Not set</option>
                    <option value="whatsapp">WhatsApp</option>
                    <option value="email">Email</option>
                    <option value="phone">Phone</option>
                  </select></label>
                  <div className="flex flex-wrap gap-3 text-sm">
                    <label className="flex items-center gap-1"><input type="checkbox" name="consent_whatsapp" defaultChecked={contact.consent_whatsapp} /> WhatsApp consent</label>
                    <label className="flex items-center gap-1"><input type="checkbox" name="consent_email" defaultChecked={contact.consent_email} /> Email consent</label>
                    <label className="flex items-center gap-1"><input type="checkbox" name="opted_out" defaultChecked={Boolean(contact.opted_out_at)} /> Opted out</label>
                  </div>
                  <Button type="submit" disabled={busy}>Save contact</Button>
                </form>
              </details>}
            </li>)}
          </ul>}
          {canWriteContacts && <form onSubmit={event => void submit(event, "contacts")}>
            <div className="field"><label htmlFor="crm-contact-name">Full name</label><input id="crm-contact-name" name="full_name" maxLength={255} required /></div>
            <div className="field"><label htmlFor="crm-contact-email">Email</label><input id="crm-contact-email" type="email" name="email" maxLength={255} /></div>
            <div className="field"><label htmlFor="crm-contact-phone">Phone</label><input id="crm-contact-phone" type="tel" name="phone" maxLength={50} /></div>
            <div className="field"><label htmlFor="crm-contact-org">Organisation</label><select id="crm-contact-org" name="organisation_id">
              <option value="">None</option>
              {organisations.map(org => <option key={org.id} value={org.id}>{org.name}</option>)}
            </select></div>
            <div className="field"><label htmlFor="crm-contact-channel">Preferred channel</label><select id="crm-contact-channel" name="preferred_channel">
              <option value="">Not set</option>
              <option value="whatsapp">WhatsApp</option>
              <option value="email">Email</option>
              <option value="phone">Phone</option>
            </select></div>
            <div className="flex flex-wrap gap-3 py-2 text-sm">
              <label className="flex items-center gap-1"><input type="checkbox" name="consent_whatsapp" /> WhatsApp consent</label>
              <label className="flex items-center gap-1"><input type="checkbox" name="consent_email" /> Email consent</label>
              <label className="flex items-center gap-1"><input type="checkbox" name="opted_out" /> Opted out</label>
            </div>
            <Button type="submit" disabled={busy}>Add contact</Button>
          </form>}
        </section>
        {canWriteEnquiries && <section className="rounded-lg border border-slate-200 bg-white p-5">
          <h2 className="mb-4 text-lg font-semibold">New enquiry</h2>
          {contacts.length === 0 ? <p>Add a contact before creating an enquiry.</p> : <form onSubmit={event => void submit(event, "enquiries")}>
            <div className="field"><label htmlFor="crm-enquiry-contact">Contact</label><select id="crm-enquiry-contact" name="contact_id" required>
              <option value="">Choose a contact</option>
              {contacts.map(contact => <option key={contact.id} value={contact.id}>{contact.full_name}</option>)}
            </select></div>
            <div className="field"><label htmlFor="crm-enquiry-service">Service</label><select id="crm-enquiry-service" name="service_id">
              <option value="">Unspecified</option>
              {services.map(svc => <option key={svc.id} value={svc.id}>{svc.code} · {svc.name}</option>)}
            </select></div>
            <div className="field"><label htmlFor="crm-enquiry-priority">Priority</label><select id="crm-enquiry-priority" name="priority" defaultValue="normal">
              {priorities.map(p => <option key={p} value={p}>{p[0].toUpperCase() + p.slice(1)}</option>)}
            </select></div>
            <div className="field"><label htmlFor="crm-enquiry-request">Original request</label><textarea id="crm-enquiry-request" name="original_request" maxLength={12000} required /></div>
            <div className="field"><label htmlFor="crm-enquiry-action">Next action</label><input id="crm-enquiry-action" name="next_action" maxLength={255} /></div>
            <div className="field"><label htmlFor="crm-enquiry-blocker">Blocker</label><input id="crm-enquiry-blocker" name="blocker" maxLength={2000} /></div>
            <label className="flex items-center gap-2 py-1 text-sm"><input type="checkbox" name="awaiting_client" /> Awaiting client</label>
            <Button type="submit" disabled={busy}>Create enquiry</Button>
          </form>}
        </section>}
      </div>
      <FirmOrganisationsAndMerges
        base={base}
        organisations={organisations}
        contacts={contacts}
        proposals={proposals}
        canWriteContacts={canWriteContacts}
        canReview={canReview}
        onOrganisationCreated={org => setOrganisations(rows => [...rows, org])}
        onProposalCreated={proposal => setProposals(rows => [proposal, ...rows])}
        onProposalReviewed={proposal => {
          setProposals(rows => rows.map(row => row.id === proposal.id ? proposal : row));
          if (proposal.status === "approved") {
            setContacts(rows => (rows ?? []).filter(row => row.id !== proposal.merged_id));
          }
        }}
      />
      <section className="rounded-lg border border-slate-200 bg-white p-5">
        <h2 className="mb-4 text-lg font-semibold">Enquiries</h2>
        <label className="field">Queue<select value={queue} disabled={busy} onChange={event => setQueue(event.target.value as keyof typeof queues)}>
          {Object.entries(queues).map(([value, label]) => <option key={value} value={value}>{label}</option>)}
        </select></label>
        {enquiries.some(row => row.website_submission_id && row.stage === "new") &&
          <p role="status" className="mb-3">New website submissions awaiting review</p>}
        {enquiries.length === 0 ? <p>No enquiries yet.</p> : <ul className="divide-y">
          {enquiries.map(enquiry => <li key={enquiry.id} className="space-y-2 py-4">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <h3 className="font-semibold">{contacts.find(contact => contact.id === enquiry.contact_id)?.full_name ?? "Enquiry"}</h3>
              <div className="flex items-center gap-2">
                <Link href={`/workspaces/${encodeURIComponent(firmId)}/enquiries/${encodeURIComponent(enquiry.id)}`} className="text-xs font-semibold text-[#1648D8] hover:underline">
                  Open case →
                </Link>
                <Button type="button" onClick={() => void openEnquiry(enquiry.id)}>Timeline</Button>
              </div>
            </div>
            <p>{enquiry.original_request}</p>
            {enquiry.website_submission_id && <details>
              <summary className="cursor-pointer">Website submission details</summary>
              <dl className="space-y-1 break-all">
                <div><dt>Submission ID</dt><dd>{enquiry.website_submission_id}</dd></div>
                <div><dt>Source URL</dt><dd>{enquiry.website_source_url}</dd></div>
                <div><dt>Consent accepted</dt><dd>{enquiry.website_consent_text}</dd></div>
              </dl>
            </details>}
            {canWriteEnquiries ? <form key={enquiry.version} className="flex flex-wrap items-end gap-3" onSubmit={event => void submit(event, "enquiries", enquiry)}>
              <div className="field"><label htmlFor={`stage-${enquiry.id}`}>Stage</label><select id={`stage-${enquiry.id}`} name="stage" defaultValue={enquiry.stage}>
                {stages.map(stage => <option key={stage} value={stage}>{stage[0].toUpperCase() + stage.slice(1)}</option>)}
              </select></div>
              <div className="field"><label htmlFor={`priority-${enquiry.id}`}>Priority</label><select id={`priority-${enquiry.id}`} name="priority" defaultValue={enquiry.priority}>
                {priorities.map(p => <option key={p} value={p}>{p[0].toUpperCase() + p.slice(1)}</option>)}
              </select></div>
              <div className="field"><label htmlFor={`service-${enquiry.id}`}>Service</label><select id={`service-${enquiry.id}`} name="service_id" defaultValue={enquiry.service_id ?? ""}>
                <option value="">Unspecified</option>
                {services.map(svc => <option key={svc.id} value={svc.id}>{svc.code}</option>)}
              </select></div>
              <div className="field"><label htmlFor={`action-${enquiry.id}`}>Next action</label><input id={`action-${enquiry.id}`} name="next_action" defaultValue={enquiry.next_action ?? ""} maxLength={255} /></div>
              <div className="field"><label htmlFor={`blocker-${enquiry.id}`}>Blocker</label><input id={`blocker-${enquiry.id}`} name="blocker" defaultValue={enquiry.blocker ?? ""} maxLength={2000} /></div>
              <label className="flex items-center gap-1 text-sm"><input type="checkbox" name="awaiting_client" defaultChecked={enquiry.awaiting_client} /> Awaiting client</label>
              <label className="field">Assigned to<select name="assigned_user_id" defaultValue={enquiry.assigned_user_id ?? ""}>
                <option value="">Unassigned</option>
                {assignees.map(member => <option key={member.id} value={member.id}>{member.name}</option>)}
                {enquiry.assigned_user_id && !assignees.some(member => member.id === enquiry.assigned_user_id) &&
                  <option value={enquiry.assigned_user_id} disabled>Former team member</option>}
              </select></label>
              <label className="field">Due date and time<input type="datetime-local" name="due_at" defaultValue={localDateTime(enquiry.due_at)} /></label>
              <Button type="submit" disabled={busy}>Save enquiry</Button>
            </form> : <p className="capitalize">{enquiry.stage}{enquiry.next_action && <> · <span className="normal-case">{enquiry.next_action}</span></>}</p>}
            {!canWriteEnquiries && <p>
              {enquiry.assigned_user_id ? "Assigned" : "Unassigned"}
              {enquiry.due_at && <> | Due <time dateTime={enquiry.due_at}>{new Date(enquiry.due_at).toLocaleString()}</time></>}
            </p>}
            {canWriteEnquiries && enquiry.stage === "qualified" && !matters.some(matter => matter.enquiry_id === enquiry.id) && <details>
              <summary className="cursor-pointer font-medium">Convert to matter</summary>
              <form className="space-y-2 pt-2" onSubmit={event => void convert(event, enquiry)}>
                <label className="field">Responsible team member<select name="responsible_user_id" required>
                  <option value="">Choose a team member</option>
                  {assignees.map(member => <option key={member.id} value={member.id}>{member.name}</option>)}
                </select></label>
                <label className="field">Matter reference<input name="reference" maxLength={255} required /></label>
                <label className="field">Evidence reference<input name="evidence_reference" maxLength={255} /></label>
                <label className="field">Handoff note<textarea name="handoff_note" rows={2} maxLength={4000} /></label>
                <p>Confirm the responsible lawyer and retain any conflict or engagement evidence separately.</p>
                <Button type="submit" disabled={busy}>Create matter for review</Button>
              </form>
            </details>}
          </li>)}
        </ul>}
      </section>
      <section className="rounded-lg border border-slate-200 bg-white p-5">
        <h2 className="mb-4 text-lg font-semibold">Matters</h2>
        {!matters.length ? <p>No matters yet.</p> : <ul className="divide-y">
          {matters.map(matter => <li className="space-y-1 py-3" key={matter.id}>
            <h3 className="font-semibold">{matter.reference}</h3>
            <p className="capitalize">{matter.status.replaceAll("_", " ")}</p>
            {matter.evidence_reference && <p>Evidence reference {matter.evidence_reference}</p>}
            {matter.handoff_note && <p className="text-sm">{matter.handoff_note}</p>}
            {canWriteEnquiries && matter.status === "pending_review" && <Button type="button" disabled={busy} onClick={() => void changeMatterStatus(matter, "open")}>Mark open</Button>}
            {canWriteEnquiries && matter.status === "open" && <Button type="button" disabled={busy} onClick={() => void changeMatterStatus(matter, "closed")}>Close matter</Button>}
          </li>)}
        </ul>}
      </section>
      {canWriteEnquiries && <FirmFollowup firmId={firmId} enquiries={enquiries}
        canReview={canReview} />}
      <FirmDocuments firmId={firmId}
        canUpload={canWriteEnquiries} canRestrict={capabilities.includes("firm:settings:write")}
        records={{
          contact: contacts.map(contact => ({ id: contact.id, label: contact.full_name })),
          enquiry: enquiries.map(enquiry => ({ id: enquiry.id, label: enquiry.original_request.slice(0, 80) })),
          matter: matters.map(matter => ({ id: matter.id, label: matter.reference })),
        }}
      />
    </>}
  </div>;
}
