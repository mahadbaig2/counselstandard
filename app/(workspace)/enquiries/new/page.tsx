"use client";

import { useState, useEffect } from "react";
import { useRouter } from "next/navigation";
import Link from "next/link";
import { useStaff } from "@/app/components/staff-gate";
import { request, type Service, type StaffUser } from "@/app/lib/crm";
import { Icon } from "@/app/components/ui";

export default function NewEnquiryPage() {
  const router = useRouter();
  const { user } = useStaff();

  const [services, setServices] = useState<Service[]>([]);
  const [users, setUsers] = useState<StaffUser[]>([]);
  const [loadingConfig, setLoadingConfig] = useState(true);

  // Form fields
  const [contactName, setContactName] = useState("");
  const [contactPhone, setContactPhone] = useState("");
  const [contactEmail, setContactEmail] = useState("");
  const [serviceCode, setServiceCode] = useState("");
  const [originalRequest, setOriginalRequest] = useState("");
  const [nextAction, setNextAction] = useState("Initial conflict check and introductory phone call");
  const [nextActionDue, setNextActionDue] = useState(() => {
    const d = new Date(Date.now() + 24 * 3600 * 1000);
    return d.toISOString().slice(0, 16);
  });
  const [priority, setPriority] = useState<"standard" | "high" | "urgent">("standard");

  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    async function loadData() {
      try {
        const [srvs, usrs] = await Promise.all([
          request<Service[]>("/services"),
          request<StaffUser[]>("/users"),
        ]);
        setServices(srvs);
        setUsers(usrs);
        if (srvs.length > 0) {
          setServiceCode(srvs[0].code);
        }
      } catch (err: any) {
        console.error("Failed to load services/users:", err);
      } finally {
        setLoadingConfig(false);
      }
    }
    loadData();
  }, []);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!contactName.trim()) {
      setError("Contact name is required.");
      return;
    }
    if (!originalRequest.trim()) {
      setError("Please describe the prospect's original request.");
      return;
    }
    if (!serviceCode) {
      setError("Please select a practice service.");
      return;
    }

    setSubmitting(true);
    setError(null);

    const idempotencyKey = `manual-${Date.now()}-${Math.random().toString(36).slice(2, 9)}`;

    try {
      const created = await request<any>("/enquiries", {
        method: "POST",
        headers: {
          "Idempotency-Key": idempotencyKey,
        },
        body: JSON.stringify({
          contact_name: contactName.trim(),
          contact_phone: contactPhone.trim() || undefined,
          contact_email: contactEmail.trim() || undefined,
          service_code: serviceCode,
          original_request: originalRequest.trim(),
          priority: priority,
          next_action: nextAction.trim() || undefined,
          next_action_due: nextActionDue ? new Date(nextActionDue).toISOString() : undefined,
        }),
      });

      router.push(`/enquiries/${created.id}`);
    } catch (err: any) {
      setError(err.message || "Failed to create manual enquiry.");
      setSubmitting(false);
    }
  };

  return (
    <div className="max-w-3xl mx-auto p-6 space-y-6">
      {/* Top breadcrumb */}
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
        <span className="text-xs text-slate-400">Manual Intake Entry</span>
      </div>

      <div className="bg-white rounded border shadow-sm p-6" style={{ borderColor: "var(--color-border)" }}>
        <div className="border-b pb-4 mb-6" style={{ borderColor: "var(--color-border)" }}>
          <h1 className="text-lg font-semibold text-slate-900">Record Inbound Enquiry</h1>
          <p className="text-xs text-slate-500 mt-1">
            Capture a prospect's initial enquiry from phone, referral, or walk-in, and assign accountable first follow-up.
          </p>
        </div>

        {error && (
          <div className="p-3 mb-6 bg-red-50 border border-red-200 text-red-700 rounded text-xs">
            {error}
          </div>
        )}

        <form onSubmit={handleSubmit} className="space-y-6 text-xs">
          {/* Contact Details Section */}
          <div className="space-y-4">
            <h2 className="text-xs font-semibold uppercase tracking-wider text-slate-500">
              1. Prospect Contact Information
            </h2>
            <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
              <div className="md:col-span-1">
                <label className="block font-medium text-slate-700 mb-1">
                  Full Name <span className="text-red-500">*</span>
                </label>
                <input
                  type="text"
                  required
                  value={contactName}
                  onChange={(e) => setContactName(e.target.value)}
                  placeholder="e.g. Eleanor Vance"
                  className="w-full px-3 py-2 rounded border bg-slate-50 focus:bg-white focus:outline-none focus:ring-1 focus:ring-blue-600"
                  style={{ borderColor: "var(--color-border)" }}
                />
              </div>

              <div>
                <label className="block font-medium text-slate-700 mb-1">
                  Phone Number
                </label>
                <input
                  type="tel"
                  value={contactPhone}
                  onChange={(e) => setContactPhone(e.target.value)}
                  placeholder="+44 20 7946 0912"
                  className="w-full px-3 py-2 rounded border bg-slate-50 focus:bg-white focus:outline-none focus:ring-1 focus:ring-blue-600"
                  style={{ borderColor: "var(--color-border)" }}
                />
              </div>

              <div>
                <label className="block font-medium text-slate-700 mb-1">
                  Email Address
                </label>
                <input
                  type="email"
                  value={contactEmail}
                  onChange={(e) => setContactEmail(e.target.value)}
                  placeholder="name@example.com"
                  className="w-full px-3 py-2 rounded border bg-slate-50 focus:bg-white focus:outline-none focus:ring-1 focus:ring-blue-600"
                  style={{ borderColor: "var(--color-border)" }}
                />
              </div>
            </div>
          </div>

          {/* Service & Request Section */}
          <div className="space-y-4 pt-4 border-t" style={{ borderColor: "var(--color-border)" }}>
            <h2 className="text-xs font-semibold uppercase tracking-wider text-slate-500">
              2. Legal Service & Request Summary
            </h2>
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              <div>
                <label className="block font-medium text-slate-700 mb-1">
                  Practice Area / Service <span className="text-red-500">*</span>
                </label>
                <select
                  required
                  value={serviceCode}
                  onChange={(e) => setServiceCode(e.target.value)}
                  className="w-full px-3 py-2 rounded border bg-slate-50 focus:bg-white focus:outline-none focus:ring-1 focus:ring-blue-600"
                  style={{ borderColor: "var(--color-border)" }}
                >
                  {services.map((s) => (
                    <option key={s.id} value={s.code}>
                      {s.name} ({s.code})
                    </option>
                  ))}
                </select>
              </div>

              <div>
                <label className="block font-medium text-slate-700 mb-1">
                  Intake Priority
                </label>
                <select
                  value={priority}
                  onChange={(e: any) => setPriority(e.target.value)}
                  className="w-full px-3 py-2 rounded border bg-slate-50 focus:bg-white focus:outline-none focus:ring-1 focus:ring-blue-600"
                  style={{ borderColor: "var(--color-border)" }}
                >
                  <option value="standard">Standard (48 hr SLA)</option>
                  <option value="high">High (24 hr SLA)</option>
                  <option value="urgent">Urgent (4 hr SLA)</option>
                </select>
              </div>
            </div>

            <div>
              <label className="block font-medium text-slate-700 mb-1">
                Original Request / Inbound Narrative <span className="text-red-500">*</span>
              </label>
              <textarea
                required
                rows={4}
                value={originalRequest}
                onChange={(e) => setOriginalRequest(e.target.value)}
                placeholder="Describe the prospect's commercial background, jurisdiction, requested timeline, and any key documents submitted..."
                className="w-full px-3 py-2 rounded border bg-slate-50 focus:bg-white focus:outline-none focus:ring-1 focus:ring-blue-600 leading-relaxed font-sans"
                style={{ borderColor: "var(--color-border)" }}
              />
            </div>
          </div>

          {/* Accountable Next Step */}
          <div className="space-y-4 pt-4 border-t" style={{ borderColor: "var(--color-border)" }}>
            <h2 className="text-xs font-semibold uppercase tracking-wider text-slate-500">
              3. Accountable Next Action
            </h2>
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              <div>
                <label className="block font-medium text-slate-700 mb-1">
                  Next Action Description
                </label>
                <input
                  type="text"
                  value={nextAction}
                  onChange={(e) => setNextAction(e.target.value)}
                  className="w-full px-3 py-2 rounded border bg-slate-50 focus:bg-white focus:outline-none focus:ring-1 focus:ring-blue-600"
                  style={{ borderColor: "var(--color-border)" }}
                />
              </div>

              <div>
                <label className="block font-medium text-slate-700 mb-1">
                  Due By
                </label>
                <input
                  type="datetime-local"
                  value={nextActionDue}
                  onChange={(e) => setNextActionDue(e.target.value)}
                  className="w-full px-3 py-2 rounded border bg-slate-50 focus:bg-white focus:outline-none focus:ring-1 focus:ring-blue-600"
                  style={{ borderColor: "var(--color-border)" }}
                />
              </div>
            </div>
          </div>

          {/* Form Actions */}
          <div className="pt-6 border-t flex items-center justify-end gap-3" style={{ borderColor: "var(--color-border)" }}>
            <Link
              href="/enquiries"
              className="px-4 py-2 rounded border bg-white hover:bg-slate-50 text-slate-700 font-medium"
              style={{ borderColor: "var(--color-border)" }}
            >
              Cancel
            </Link>
            <button
              type="submit"
              disabled={submitting}
              className="px-5 py-2 rounded bg-blue-600 hover:bg-blue-700 text-white font-medium disabled:opacity-50 transition-colors"
            >
              {submitting ? "Saving Enquiry..." : "Create Enquiry"}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
