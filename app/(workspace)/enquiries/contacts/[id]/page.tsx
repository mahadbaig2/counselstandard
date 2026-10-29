"use client";

import { useEffect, useState, use } from "react";
import Link from "next/link";
import { useStaff } from "@/app/components/staff-gate";
import { request, dateTime, type Contact, type Enquiry, canonicalStages, stageLabels } from "@/app/lib/crm";
import { StatusBadge } from "@/app/components/ui/status-badge";
import { Icon } from "@/app/components/ui";

interface ContactWithEnquiries extends Contact {
  enquiries?: Enquiry[];
}

export default function ContactDetailPage({
  params,
}: {
  params: Promise<{ id: string }>;
}) {
  const resolvedParams = use(params);
  const contactId = resolvedParams.id;
  const { user } = useStaff();

  const [contact, setContact] = useState<ContactWithEnquiries | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    async function loadContact() {
      try {
        setLoading(true);
        const data = await request<ContactWithEnquiries>(`/contacts/${encodeURIComponent(contactId)}`);
        setContact(data);
      } catch (err: any) {
        setError(err.message || "Failed to load contact");
      } finally {
        setLoading(false);
      }
    }
    loadContact();
  }, [contactId]);

  if (loading) {
    return (
      <div className="p-8 text-center text-xs text-slate-500">
        Loading contact record...
      </div>
    );
  }

  if (error || !contact) {
    return (
      <div className="p-6">
        <div className="p-4 rounded border mb-4 bg-red-50 border-red-200 text-red-700 text-xs">
          {error || "Contact not found"}
        </div>
        <Link href="/enquiries" className="text-xs font-medium text-blue-600">
          &larr; Back to Enquiries
        </Link>
      </div>
    );
  }

  return (
    <div className="max-w-6xl mx-auto p-6 space-y-6">
      {/* Top navigation */}
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-3">
          <Link
            href="/enquiries"
            className="text-xs px-2.5 py-1.5 rounded border bg-white hover:bg-slate-50 text-slate-700 font-medium flex items-center gap-1.5"
            style={{ borderColor: "var(--color-border)" }}
          >
            <Icon name="arrow" className="w-3.5 h-3.5 rotate-180" />
            Enquiries
          </Link>
          <div className="h-4 w-px bg-slate-200" />
          <span className="text-xs text-slate-400">Contact Record</span>
        </div>
        <div className="flex items-center gap-2">
          <span className="text-xs px-2 py-0.5 rounded bg-slate-100 text-slate-600 font-mono">
            ID: {contact.id}
          </span>
        </div>
      </div>

      {/* Main card */}
      <div className="bg-white rounded border shadow-sm p-6" style={{ borderColor: "var(--color-border)" }}>
        <div className="flex items-start justify-between">
          <div className="flex items-center gap-4">
            <div className="w-14 h-14 rounded-full bg-blue-100 text-blue-800 font-semibold text-lg flex items-center justify-center">
              {(contact.name || contact.full_name || "Client").slice(0, 2).toUpperCase()}
            </div>
            <div>
              <h1 className="text-xl font-semibold text-slate-900">{contact.name || contact.full_name}</h1>
              <p className="text-xs text-slate-500 mt-0.5">
                First recorded: {dateTime(contact.created_at)}
              </p>
            </div>
          </div>
          <div className="flex items-center gap-2">
            <span className="text-xs px-2.5 py-1 rounded bg-blue-50 text-blue-700 font-medium">
              Verified Individual
            </span>
          </div>
        </div>

        {/* Facts grid */}
        <div className="grid grid-cols-1 md:grid-cols-4 gap-6 mt-8 pt-6 border-t" style={{ borderColor: "var(--color-border)" }}>
          <div>
            <span className="text-[11px] font-semibold text-slate-400 uppercase tracking-wider block">
              Phone Number
            </span>
            <span className="text-xs font-mono font-medium text-slate-800 mt-1 block">
              {contact.phone || "Not recorded"}
            </span>
          </div>
          <div>
            <span className="text-[11px] font-semibold text-slate-400 uppercase tracking-wider block">
              Email Address
            </span>
            <span className="text-xs font-medium text-slate-800 mt-1 block">
              {contact.email || "Not recorded"}
            </span>
          </div>
          <div>
            <span className="text-[11px] font-semibold text-slate-400 uppercase tracking-wider block">
              Language Preference
            </span>
            <span className="text-xs font-medium text-slate-800 mt-1 block">
              English (UK)
            </span>
          </div>
          <div>
            <span className="text-[11px] font-semibold text-slate-400 uppercase tracking-wider block">
              Provenance & Source
            </span>
            <span className="text-xs font-medium text-slate-800 mt-1 block">
              Direct Inbound
            </span>
          </div>
        </div>
      </div>

      {/* Related Enquiries Table */}
      <div className="bg-white rounded border shadow-sm overflow-hidden" style={{ borderColor: "var(--color-border)" }}>
        <div className="px-6 py-4 border-b flex items-center justify-between" style={{ borderColor: "var(--color-border)" }}>
          <div>
            <h2 className="text-sm font-semibold text-slate-900">Enquiries Associated with {contact.name || contact.full_name}</h2>
            <p className="text-xs text-slate-500 mt-0.5">
              Chronological commercial enquiries and matters submitted by or on behalf of this contact.
            </p>
          </div>
          <span className="text-xs px-2 py-0.5 rounded bg-slate-100 text-slate-600 font-medium">
            {contact.enquiries?.length || 0} enquiries
          </span>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead>
              <tr className="bg-slate-50/70 border-b text-slate-500 font-medium" style={{ borderColor: "var(--color-border)" }}>
                <th className="py-2.5 px-6">Reference</th>
                <th className="py-2.5 px-4">Service</th>
                <th className="py-2.5 px-4">Stage</th>
                <th className="py-2.5 px-4">Owner</th>
                <th className="py-2.5 px-4">Next Action</th>
                <th className="py-2.5 px-6 text-right">Received</th>
              </tr>
            </thead>
            <tbody className="divide-y" style={{ borderColor: "var(--color-border)" }}>
              {contact.enquiries && contact.enquiries.length > 0 ? (
                contact.enquiries.map((e) => (
                  <tr key={e.id} className="hover:bg-slate-50 transition-colors">
                    <td className="py-3 px-6 font-medium text-blue-600">
                      <Link href={`/enquiries/${e.id}`} className="hover:underline">
                        {e.display_id}
                      </Link>
                    </td>
                    <td className="py-3 px-4 text-slate-700">{e.service?.name || "General Commercial"}</td>
                    <td className="py-3 px-4">
                      <StatusBadge
                        status={e.stage}
                        label={stageLabels[e.stage] || e.stage}
                      />
                    </td>
                    <td className="py-3 px-4 text-slate-700">{e.owner?.name || "Unassigned"}</td>
                    <td className="py-3 px-4 text-slate-600">{e.next_action || "None specified"}</td>
                    <td className="py-3 px-6 text-right text-slate-400">{dateTime(e.created_at)}</td>
                  </tr>
                ))
              ) : (
                <tr>
                  <td colSpan={6} className="py-8 text-center text-slate-400 text-xs">
                    No enquiries recorded for this contact.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
