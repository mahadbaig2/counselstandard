"use client";

import { useEffect, useState, use } from "react";
import Link from "next/link";
import {
  request,
  dateTime,
  initials,
  formatChannel,
  type Contact,
  type Enquiry,
  stageLabels,
} from "@/app/lib/crm";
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

  const [contact, setContact] = useState<ContactWithEnquiries | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    async function loadContact() {
      try {
        setLoading(true);
        const data = await request<ContactWithEnquiries>(
          `/contacts/${encodeURIComponent(contactId)}`,
        );
        setContact(data);
      } catch (err: unknown) {
        setError(err instanceof Error ? err.message : "Failed to load contact");
      } finally {
        setLoading(false);
      }
    }
    void loadContact();
  }, [contactId]);

  if (loading) {
    return (
      <div className="p-8 text-center text-xs text-slate-500">
        Loading contact record…
      </div>
    );
  }

  if (error || !contact) {
    return (
      <div className="p-6">
        <div className="p-4 rounded border mb-4 bg-red-50 border-red-200 text-red-700 text-xs">
          {error || "Contact not found"}
        </div>
        <Link href="/enquiries" className="text-xs font-medium text-[#1648D8]">
          ← Back to enquiries
        </Link>
      </div>
    );
  }

  const displayName = contact.full_name || contact.name || "Client";
  const phoneValue = contact.primary_phone || contact.phone || "Not recorded";
  const emailValue = contact.primary_email || contact.email || "Not recorded";
  const enquiriesList = contact.enquiries || [];
  const latestEnquiry = enquiriesList[0] || null;
  const primaryOwner =
    latestEnquiry?.owner_name || latestEnquiry?.owner?.name || "Unassigned";
  const primaryService =
    latestEnquiry?.service_name ||
    latestEnquiry?.service?.name ||
    "Commercial Advisory";
  const primarySource = latestEnquiry
    ? formatChannel(latestEnquiry.source_channel)
    : "Web form";

  return (
    <div className="max-w-6xl mx-auto p-6 space-y-6">
      {/* Top navigation */}
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-3">
          <Link
            href="/enquiries"
            className="text-xs px-2.5 py-1.5 rounded border border-[#DCE2EA] bg-white hover:bg-slate-50 text-slate-700 font-medium flex items-center gap-1.5"
          >
            <Icon name="arrow" className="w-3.5 h-3.5 rotate-180" />
            Enquiries
          </Link>
          <div className="h-4 w-px bg-slate-200" />
          <span className="text-xs text-slate-500">Contact record</span>
        </div>
        <div className="flex items-center gap-2">
          <span className="text-xs px-2.5 py-1 rounded bg-[#F5F7FA] border border-[#DCE2EA] text-[#526174] font-mono">
            {contact.display_id}
          </span>
        </div>
      </div>

      {/* Main card */}
      <div className="bg-white rounded border border-[#DCE2EA] shadow-xs p-6">
        <div className="flex items-start justify-between">
          <div className="flex items-center gap-4">
            <div className="w-14 h-14 rounded-full bg-[#EDF3FF] text-[#1648D8] font-bold text-lg flex items-center justify-center border border-blue-200">
              {initials(displayName)}
            </div>
            <div>
              <h1 className="text-xl font-bold text-[#172334]">{displayName}</h1>
              <p className="text-xs text-[#526174] mt-0.5">
                First recorded: {dateTime(contact.created_at)} · Primary owner:{" "}
                <strong className="font-semibold text-[#172334]">
                  {primaryOwner}
                </strong>
              </p>
            </div>
          </div>
          <div className="flex items-center gap-2">
            <span className="text-xs px-2.5 py-1 rounded bg-[#EDF3FF] text-[#1648D8] font-semibold border border-blue-200 capitalize">
              {contact.relationship_type === "client"
                ? "Instructed client"
                : "Prospect"}
            </span>
          </div>
        </div>

        {/* Facts grid */}
        <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-4 gap-6 mt-8 pt-6 border-t border-[#DCE2EA]">
          <div>
            <span className="text-[11px] font-semibold text-[#526174] uppercase tracking-wider block">
              Phone number
            </span>
            <span className="text-xs font-mono font-medium text-[#172334] mt-1 block">
              {phoneValue}
            </span>
          </div>
          <div>
            <span className="text-[11px] font-semibold text-[#526174] uppercase tracking-wider block">
              Email address
            </span>
            <span className="text-xs font-medium text-[#172334] mt-1 block break-all">
              {emailValue}
            </span>
          </div>
          <div>
            <span className="text-[11px] font-semibold text-[#526174] uppercase tracking-wider block">
              Practice service
            </span>
            <span className="text-xs font-medium text-[#172334] mt-1 block">
              {primaryService}
            </span>
          </div>
          <div>
            <span className="text-[11px] font-semibold text-[#526174] uppercase tracking-wider block">
              Owner & channel
            </span>
            <span className="text-xs font-medium text-[#172334] mt-1 block">
              {primaryOwner} · {primarySource}
            </span>
          </div>
        </div>
      </div>

      {/* Related Enquiries Table */}
      <div className="bg-white rounded border border-[#DCE2EA] shadow-xs overflow-hidden">
        <div className="px-6 py-4 border-b border-[#DCE2EA] flex items-center justify-between bg-[#F8FAFC]">
          <div>
            <h2 className="text-sm font-bold text-[#172334]">
              Enquiries for {displayName}
            </h2>
            <p className="text-xs text-[#526174] mt-0.5">
              Enquiries and matters linked to this contact.
            </p>
          </div>
          <span className="text-xs px-2.5 py-0.5 rounded bg-white border border-[#DCE2EA] text-[#526174] font-semibold">
            {enquiriesList.length}{" "}
            {enquiriesList.length === 1 ? "enquiry" : "enquiries"}
          </span>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead>
              <tr className="bg-[#F1F5F9]/60 border-b border-[#DCE2EA] text-[#526174] font-semibold uppercase text-[10px] tracking-wider">
                <th className="py-2.5 px-6">Reference</th>
                <th className="py-2.5 px-4">Service</th>
                <th className="py-2.5 px-4">Stage</th>
                <th className="py-2.5 px-4">Owner</th>
                <th className="py-2.5 px-4">Next action</th>
                <th className="py-2.5 px-6 text-right">Action</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#DCE2EA]">
              {enquiriesList.length > 0 ? (
                enquiriesList.map((e) => (
                  <tr
                    key={e.id}
                    className="hover:bg-[#F8FAFC] transition-colors"
                  >
                    <td className="py-3 px-6 font-semibold text-[#1648D8]">
                      <Link
                        href={`/enquiries/${e.id}`}
                        className="hover:underline"
                      >
                        {e.display_id}
                      </Link>
                    </td>
                    <td className="py-3 px-4 text-[#172334]">
                      {e.service_name || e.service?.name || "—"}
                    </td>
                    <td className="py-3 px-4">
                      <StatusBadge
                        status={e.stage}
                        label={stageLabels[e.stage] || e.stage}
                      />
                    </td>
                    <td className="py-3 px-4 text-[#172334]">
                      {e.owner_name || e.owner?.name || "Unassigned"}
                    </td>
                    <td className="py-3 px-4 text-[#526174] max-w-[260px] truncate">
                      {e.next_action || "—"}
                    </td>
                    <td className="py-3 px-6 text-right">
                      <Link
                        href={`/enquiries/${e.id}`}
                        className="text-xs font-semibold text-[#1648D8] hover:underline"
                      >
                        Open enquiry →
                      </Link>
                    </td>
                  </tr>
                ))
              ) : (
                <tr>
                  <td
                    colSpan={6}
                    className="py-8 text-center text-[#526174] text-xs"
                  >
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
