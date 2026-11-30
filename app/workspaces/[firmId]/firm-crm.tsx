"use client";

import { useEffect, useRef, useState, type FormEvent } from "react";
import { Button } from "../../components/ui";

type Contact = { id: string; full_name: string; email: string | null; phone: string | null };
type Enquiry = { id: string; contact_id: string; original_request: string; next_action: string | null; stage: string; version: number };
const stages = ["new", "contacted", "qualified", "closed"];

async function workspaceRequest<T>(url: string, init?: RequestInit): Promise<T> {
  const response = await fetch(url, { ...init, cache: "no-store" });
  const payload = await response.json().catch(() => null);
  if (!response.ok) throw new Error(typeof payload?.detail === "string" ? payload.detail : "Unable to complete this request.");
  return payload;
}

export function FirmCrm({ firmId }: { firmId: string }) {
  const base = `/api/firm-workspaces/${encodeURIComponent(firmId)}`;
  const [contacts, setContacts] = useState<Contact[] | null>(null);
  const [enquiries, setEnquiries] = useState<Enquiry[] | null>(null);
  const [capabilities, setCapabilities] = useState<string[]>([]);
  const canWriteContacts = capabilities.includes("firm:contacts:write");
  const canWriteEnquiries = capabilities.includes("firm:enquiries:write");
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [busy, setBusy] = useState(false);
  const pendingEnquiry = useRef<{ body: string; key: string } | null>(null);

  useEffect(() => {
    const controller = new AbortController();
    Promise.all([
      workspaceRequest<Contact[]>(base + "/contacts", { signal: controller.signal }),
      workspaceRequest<Enquiry[]>(base + "/enquiries", { signal: controller.signal }),
      workspaceRequest<string[]>(base + "/capabilities", { signal: controller.signal }),
    ]).then(([contactRows, enquiryRows, permissions]) => {
      if (!controller.signal.aborted) {
        setContacts(contactRows);
        setEnquiries(enquiryRows);
        setCapabilities(permissions);
      }
    }).catch((cause) => {
      if (!controller.signal.aborted) setError(cause.message);
    });
    return () => controller.abort();
  }, [base]);

  async function submit(event: FormEvent<HTMLFormElement>, section: "contacts" | "enquiries", item?: Enquiry) {
    event.preventDefault();
    const form = event.currentTarget;
    const data = Object.fromEntries(new FormData(form));
    if (data.next_action === "") delete data.next_action;
    const body = JSON.stringify(item ? { ...data, version: item.version } : data);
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
        if (!item) pendingEnquiry.current = null;
      }
      if (!item) form.reset();
      setNotice("Saved.");
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Unable to save.");
    } finally {
      setBusy(false);
    }
  }

  return <div className="space-y-5">
    {error && <p role="alert">{error}</p>}
    {notice && <p role="status">{notice}</p>}
    {!contacts && !error && <p role="status">Loading CRM records…</p>}
    {contacts && enquiries && <>
      <div className="grid gap-5 md:grid-cols-2">
        <section className="rounded-lg border border-slate-200 bg-white p-5">
          <h2 className="mb-4 text-lg font-semibold">Contacts</h2>
          {!contacts.length ? <p>No contacts yet.</p> : <ul className="mb-4 divide-y">
            {contacts.map(contact => <li key={contact.id} className="py-2">
              <strong>{contact.full_name}</strong>
              {(contact.email || contact.phone) && <p>{[contact.email, contact.phone].filter(Boolean).join(" · ")}</p>}
            </li>)}
          </ul>}
          {canWriteContacts && <form onSubmit={event => void submit(event, "contacts")}>
            <div className="field"><label htmlFor="crm-contact-name">Full name</label><input id="crm-contact-name" name="full_name" maxLength={255} required /></div>
            <div className="field"><label htmlFor="crm-contact-email">Email</label><input id="crm-contact-email" type="email" name="email" maxLength={255} /></div>
            <div className="field"><label htmlFor="crm-contact-phone">Phone</label><input id="crm-contact-phone" type="tel" name="phone" maxLength={50} /></div>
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
            <div className="field"><label htmlFor="crm-enquiry-request">Original request</label><textarea id="crm-enquiry-request" name="original_request" maxLength={12000} required /></div>
            <div className="field"><label htmlFor="crm-enquiry-action">Next action</label><input id="crm-enquiry-action" name="next_action" maxLength={255} /></div>
            <Button type="submit" disabled={busy}>Create enquiry</Button>
          </form>}
        </section>}
      </div>
      <section className="rounded-lg border border-slate-200 bg-white p-5">
        <h2 className="mb-4 text-lg font-semibold">Enquiries</h2>
        {enquiries.length === 0 ? <p>No enquiries yet.</p> : <ul className="divide-y">
          {enquiries.map(enquiry => <li key={enquiry.id} className="space-y-2 py-4">
            <h3 className="font-semibold">{contacts.find(contact => contact.id === enquiry.contact_id)?.full_name ?? "Enquiry"}</h3>
            <p>{enquiry.original_request}</p>
            {canWriteEnquiries ? <form key={enquiry.version} className="flex flex-wrap items-end gap-3" onSubmit={event => void submit(event, "enquiries", enquiry)}>
              <div className="field"><label htmlFor={`stage-${enquiry.id}`}>Stage</label><select id={`stage-${enquiry.id}`} name="stage" defaultValue={enquiry.stage}>
                {stages.map(stage => <option key={stage} value={stage}>{stage[0].toUpperCase() + stage.slice(1)}</option>)}
              </select></div>
              <div className="field"><label htmlFor={`action-${enquiry.id}`}>Next action</label><input id={`action-${enquiry.id}`} name="next_action" defaultValue={enquiry.next_action ?? ""} maxLength={255} /></div>
              <Button type="submit" disabled={busy}>Save enquiry</Button>
            </form> : <p className="capitalize">{enquiry.stage}{enquiry.next_action && <> · <span className="normal-case">{enquiry.next_action}</span></>}</p>}
          </li>)}
        </ul>}
      </section>
    </>}
  </div>;
}
