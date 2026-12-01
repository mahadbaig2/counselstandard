"use client";

import Link from "next/link";
import { use, useEffect, useState, type FormEvent } from "react";
import { Button } from "../../../../components/ui";

type Contact = {
  id: string;
  full_name: string;
  email: string | null;
  phone: string | null;
  version: number;
  preferred_channel?: string | null;
  consent_whatsapp?: boolean;
  consent_email?: boolean;
  opted_out_at?: string | null;
  normalized_email?: string | null;
  normalized_phone?: string | null;
};

type Enquiry = {
  id: string;
  contact_id: string;
  original_request: string;
  stage: string;
  created_at: string;
};

export default function ContactDetailPage({
  params,
}: {
  params: Promise<{ firmId: string; contactId: string }>;
}) {
  const { firmId, contactId } = use(params);
  const base = `/api/firm-workspaces/${encodeURIComponent(firmId)}`;
  const root = `/workspaces/${encodeURIComponent(firmId)}`;

  const [contact, setContact] = useState<Contact | null>(null);
  const [enquiries, setEnquiries] = useState<Enquiry[]>([]);
  const [duplicates, setDuplicates] = useState<Contact[]>([]);
  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [phone, setPhone] = useState("");
  const [preferredChannel, setPreferredChannel] = useState("whatsapp");
  const [consentWhatsapp, setConsentWhatsapp] = useState(false);
  const [consentEmail, setConsentEmail] = useState(false);
  const [optedOut, setOptedOut] = useState(false);
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState("");
  const [error, setError] = useState("");

  useEffect(() => {
    let active = true;
    Promise.all([
      fetch(`${base}/contacts`, { cache: "no-store" }).then((r) => (r.ok ? r.json() : [])),
      fetch(`${base}/enquiries`, { cache: "no-store" }).then((r) => (r.ok ? r.json() : [])),
      fetch(`${base}/contacts/${encodeURIComponent(contactId)}/duplicates`, { cache: "no-store" })
        .then((r) => (r.ok ? r.json() : []))
        .catch(() => []),
    ])
      .then(([contactsList, enqList, dupList]) => {
        if (!active) return;
        const found = (contactsList as Contact[]).find((c) => c.id === contactId) ?? null;
        setContact(found);
        if (found) {
          setFullName(found.full_name);
          setEmail(found.email ?? "");
          setPhone(found.phone ?? "");
          setPreferredChannel(found.preferred_channel ?? "whatsapp");
          setConsentWhatsapp(Boolean(found.consent_whatsapp));
          setConsentEmail(Boolean(found.consent_email));
          setOptedOut(Boolean(found.opted_out_at));
        }
        setEnquiries((enqList as Enquiry[]).filter((e) => e.contact_id === contactId));
        setDuplicates(Array.isArray(dupList) ? dupList : []);
      })
      .catch(() => {
        if (active) setError("Unable to load contact record.");
      });
    return () => {
      active = false;
    };
  }, [base, contactId]);

  async function save(event: FormEvent) {
    event.preventDefault();
    if (!contact) return;
    setBusy(true);
    setError("");
    setNotice("");
    try {
      const res = await fetch(`${base}/contacts/${encodeURIComponent(contact.id)}`, {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          full_name: fullName,
          email: email.trim() || null,
          phone: phone.trim() || null,
          preferred_channel: preferredChannel,
          consent_whatsapp: consentWhatsapp,
          consent_email: consentEmail,
          opted_out: optedOut,
          version: contact.version,
        }),
      });
      if (!res.ok) {
        const payload = await res.json().catch(() => null);
        throw new Error(typeof payload?.detail === "string" ? payload.detail : "Could not update contact.");
      }
      setContact(await res.json());
      setNotice("Contact updated.");
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Could not update contact.");
    } finally {
      setBusy(false);
    }
  }

  if (!contact && !error) return <p role="status" className="text-sm text-[#526174]">Loading contact…</p>;
  if (!contact) {
    return (
      <div className="space-y-3">
        <p role="alert" className="text-sm text-red-700">{error || "Contact not found."}</p>
        <Link href={`${root}/enquiries`} className="text-sm text-[#1648D8] underline">← Back to CRM</Link>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <Link href={`${root}/enquiries`} className="text-xs font-medium text-[#1648D8] underline">← CRM & Matters</Link>
          <h2 className="mt-1 text-xl font-semibold text-[#172334]">{contact.full_name}</h2>
          <p className="text-xs text-[#526174]">
            Normalized: {contact.normalized_email ?? "—"} · {contact.normalized_phone ?? "—"} · v{contact.version}
          </p>
        </div>
      </div>

      {notice && <p role="status" className="rounded border border-emerald-200 bg-emerald-50 px-4 py-2 text-sm text-emerald-800">{notice}</p>}
      {error && <p role="alert" className="rounded border border-red-200 bg-red-50 px-4 py-2 text-sm text-red-700">{error}</p>}

      <div className="grid gap-6 lg:grid-cols-12">
        <form onSubmit={save} className="lg:col-span-6 rounded-lg border border-[#DCE2EA] bg-white p-5 space-y-3 shadow-xs">
          <h3 className="text-sm font-semibold text-[#172334]">Profile, preferences & consent</h3>
          <div className="field"><label htmlFor="c-name">Full name</label><input id="c-name" required value={fullName} onChange={(e) => setFullName(e.target.value)} /></div>
          <div className="field"><label htmlFor="c-email">Email</label><input id="c-email" type="email" value={email} onChange={(e) => setEmail(e.target.value)} /></div>
          <div className="field"><label htmlFor="c-phone">Phone</label><input id="c-phone" value={phone} onChange={(e) => setPhone(e.target.value)} /></div>
          <div className="field">
            <label htmlFor="c-channel">Preferred channel</label>
            <select id="c-channel" value={preferredChannel} onChange={(e) => setPreferredChannel(e.target.value)}>
              <option value="whatsapp">WhatsApp</option>
              <option value="email">Email</option>
              <option value="phone">Phone</option>
            </select>
          </div>
          <label className="flex items-center gap-2 text-sm"><input type="checkbox" className="h-4 w-4 w-auto min-h-0" checked={consentWhatsapp} onChange={(e) => setConsentWhatsapp(e.target.checked)} /> WhatsApp consent</label>
          <label className="flex items-center gap-2 text-sm"><input type="checkbox" className="h-4 w-4 w-auto min-h-0" checked={consentEmail} onChange={(e) => setConsentEmail(e.target.checked)} /> Email consent</label>
          <label className="flex items-center gap-2 text-sm text-red-700"><input type="checkbox" className="h-4 w-4 w-auto min-h-0" checked={optedOut} onChange={(e) => setOptedOut(e.target.checked)} /> Opted out of communications</label>
          <Button variant="primary" type="submit" disabled={busy}>{busy ? "Saving…" : "Save contact"}</Button>
        </form>

        <div className="lg:col-span-6 space-y-6">
          <section className="rounded-lg border border-[#DCE2EA] bg-white p-5 space-y-3 shadow-xs">
            <h3 className="text-sm font-semibold text-[#172334]">Linked enquiries ({enquiries.length})</h3>
            {enquiries.length === 0 ? (
              <p className="text-xs text-[#526174]">No enquiries for this contact yet.</p>
            ) : (
              <ul className="divide-y divide-slate-100">
                {enquiries.map((enq) => (
                  <li key={enq.id} className="py-2.5 flex items-center justify-between gap-2 text-sm">
                    <Link href={`${root}/enquiries/${encodeURIComponent(enq.id)}`} className="font-medium text-[#1648D8] hover:underline truncate">
                      {enq.original_request.slice(0, 72)}
                    </Link>
                    <span className="rounded bg-slate-100 px-2 py-0.5 text-xs uppercase text-[#526174]">{enq.stage}</span>
                  </li>
                ))}
              </ul>
            )}
          </section>

          <section className="rounded-lg border border-[#DCE2EA] bg-white p-5 space-y-3 shadow-xs">
            <h3 className="text-sm font-semibold text-[#172334]">Potential duplicates ({duplicates.length})</h3>
            {duplicates.length === 0 ? (
              <p className="text-xs text-[#526174]">No duplicate contacts detected.</p>
            ) : (
              <ul className="divide-y divide-slate-100 text-sm">
                {duplicates.map((d) => (
                  <li key={d.id} className="py-2 flex items-center justify-between">
                    <span>{d.full_name} ({d.email ?? d.phone ?? "—"})</span>
                    <Link href={`${root}/contacts/${encodeURIComponent(d.id)}`} className="text-xs text-[#1648D8] underline">Inspect</Link>
                  </li>
                ))}
              </ul>
            )}
          </section>
        </div>
      </div>
    </div>
  );
}
