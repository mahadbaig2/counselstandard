"use client";

import Link from "next/link";
import { use, useCallback, useEffect, useState, type FormEvent } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import { Button } from "../../../../components/ui";
import { FirmDocuments } from "../../firm-documents";
import { FirmFollowup } from "../../firm-followup";
import { useWorkspace } from "../../workspace-context";

type Enquiry = {
  id: string;
  contact_id: string;
  original_request: string;
  next_action: string | null;
  stage: "new" | "qualified" | "converted" | "closed";
  priority?: "low" | "normal" | "high" | "urgent";
  blocker?: string | null;
  awaiting_client?: boolean;
  version: number;
  source_channel: string;
  website_source_url: string | null;
  website_consent_text: string | null;
  created_at: string;
  assigned_user_id: string | null;
  due_at: string | null;
  first_response_at?: string | null;
};

type Contact = {
  id: string;
  full_name: string;
  email: string | null;
  phone: string | null;
  preferred_channel?: string | null;
  consent_whatsapp?: boolean;
  consent_email?: boolean;
  opted_out_at?: string | null;
};

type Matter = {
  id: string;
  enquiry_id: string;
  reference: string;
  title: string;
  status: string;
  responsible_user_id: string;
  handoff_note?: string | null;
};

type TimelineEvent = {
  id: string;
  kind: string;
  summary: string;
  created_at: string;
  actor_name?: string | null;
};

type DocumentRow = {
  id: string;
  filename: string;
  scan_status?: string;
  version?: number;
  extraction_status?: string;
  sensitivity?: string;
  created_at: string;
};

type ConversationRow = {
  id: string;
  contact_id: string | null;
  status: string;
  channel_phone?: string | null;
  last_message_at?: string | null;
};

type MessageRow = {
  id: string;
  direction: string;
  body: string | null;
  delivery_status: string;
  created_at: string;
};

type DetailTab = "overview" | "conversation" | "documents" | "brief" | "review" | "activity";

const TABS: { id: DetailTab; label: string }[] = [
  { id: "overview", label: "Overview" },
  { id: "conversation", label: "Conversation" },
  { id: "documents", label: "Documents" },
  { id: "brief", label: "Case Brief" },
  { id: "review", label: "Review" },
  { id: "activity", label: "Activity" },
];

export default function EnquiryDetailPage({
  params,
}: {
  params: Promise<{ firmId: string; enquiryId: string }>;
}) {
  const { firmId, enquiryId } = use(params);
  const router = useRouter();
  const searchParams = useSearchParams();
  const { firm } = useWorkspace();

  const tabParam = searchParams.get("tab") as DetailTab | null;
  const activeTab: DetailTab = tabParam && TABS.some((t) => t.id === tabParam) ? tabParam : "overview";

  const base = `/api/firm-workspaces/${encodeURIComponent(firmId)}`;
  const root = `/workspaces/${encodeURIComponent(firmId)}`;

  const [enquiry, setEnquiry] = useState<Enquiry | null>(null);
  const [contact, setContact] = useState<Contact | null>(null);
  const [matter, setMatter] = useState<Matter | null>(null);
  const [timeline, setTimeline] = useState<TimelineEvent[]>([]);
  const [documents, setDocuments] = useState<DocumentRow[]>([]);
  const [conversations, setConversations] = useState<ConversationRow[]>([]);
  const [messages, setMessages] = useState<MessageRow[]>([]);
  const [docPreviews, setDocPreviews] = useState<Record<string, string>>({});
  const [capabilities, setCapabilities] = useState<string[]>([]);
  const [assignees, setAssignees] = useState<{ user_id: string; name: string }[]>([]);

  // Editable overview form state (preserved on 409 conflict)
  const [stage, setStage] = useState<Enquiry["stage"]>("new");
  const [priority, setPriority] = useState<NonNullable<Enquiry["priority"]>>("normal");
  const [nextAction, setNextAction] = useState("");
  const [blocker, setBlocker] = useState("");
  const [awaitingClient, setAwaitingClient] = useState(false);

  // Matter conversion state
  const [matterRef, setMatterRef] = useState("");
  const [matterTitle, setMatterTitle] = useState("");
  const [matterOwner, setMatterOwner] = useState("");
  const [handoffNote, setHandoffNote] = useState("");

  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [conflictNotice, setConflictNotice] = useState("");
  const [notice, setNotice] = useState("");

  const loadEnquiry = useCallback(async (preserveEdits = false) => {
    setError("");
    const res = await fetch(`${base}/enquiries/${encodeURIComponent(enquiryId)}`, { cache: "no-store" });
    if (!res.ok) throw new Error(res.status === 404 ? "Enquiry not found." : "Unable to load enquiry.");
    const data: Enquiry = await res.json();
    setEnquiry(data);
    if (!preserveEdits) {
      setStage(data.stage);
      setPriority(data.priority ?? "normal");
      setNextAction(data.next_action ?? "");
      setBlocker(data.blocker ?? "");
      setAwaitingClient(Boolean(data.awaiting_client));
    }
    return data;
  }, [base, enquiryId]);

  useEffect(() => {
    let active = true;
    setLoading(true);
    loadEnquiry()
      .then(async (enq) => {
        const [contactsRes, mattersRes, timelineRes, docsRes, capsRes, assigneesRes, convsRes] = await Promise.all([
          fetch(`${base}/contacts`, { cache: "no-store" }).then((r) => (r.ok ? r.json() : [])).catch(() => []),
          fetch(`${base}/matters`, { cache: "no-store" }).then((r) => (r.ok ? r.json() : [])).catch(() => []),
          fetch(`${base}/enquiries/${encodeURIComponent(enquiryId)}/timeline`, { cache: "no-store" })
            .then((r) => (r.ok ? r.json() : []))
            .catch(() => []),
          fetch(`${base}/documents?record_type=enquiry&record_id=${encodeURIComponent(enquiryId)}`, { cache: "no-store" })
            .then((r) => (r.ok ? r.json() : []))
            .catch(() => []),
          fetch(`${base}/capabilities`, { cache: "no-store" }).then((r) => (r.ok ? r.json() : [])).catch(() => []),
          fetch(`${base}/matter-assignees`, { cache: "no-store" }).then((r) => (r.ok ? r.json() : [])).catch(() => []),
          fetch(`${base}/whatsapp/conversations`, { cache: "no-store" }).then((r) => (r.ok ? r.json() : [])).catch(() => []),
        ]);
        if (!active) return;
        const matchedContact = (contactsRes as Contact[]).find((c) => c.id === enq.contact_id) ?? null;
        setContact(matchedContact);
        const matchedMatter = (mattersRes as Matter[]).find((m) => m.enquiry_id === enq.id) ?? null;
        setMatter(matchedMatter);
        setTimeline(Array.isArray(timelineRes) ? timelineRes : []);
        setDocuments(Array.isArray(docsRes) ? docsRes : []);
        setCapabilities(Array.isArray(capsRes) ? capsRes : []);
        const listAssignees = Array.isArray(assigneesRes) ? assigneesRes : [];
        setAssignees(listAssignees);
        if (listAssignees.length > 0 && !matterOwner) setMatterOwner(listAssignees[0].user_id);

        const relatedConvs = (Array.isArray(convsRes) ? convsRes : []).filter(
          (c: ConversationRow) => c.contact_id === enq.contact_id,
        );
        setConversations(relatedConvs);
        if (relatedConvs.length > 0) {
          const msgRes = await fetch(
            `${base}/whatsapp/conversations/${encodeURIComponent(relatedConvs[0].id)}/messages`,
            { cache: "no-store" },
          ).then((r) => (r.ok ? r.json() : [])).catch(() => []);
          if (active && Array.isArray(msgRes)) setMessages(msgRes);
        }
      })
      .catch((cause) => {
        if (active) setError(cause instanceof Error ? cause.message : "Unable to load enquiry.");
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [base, enquiryId, loadEnquiry, matterOwner]);

  function switchTab(tab: DetailTab) {
    router.push(`${root}/enquiries/${encodeURIComponent(enquiryId)}?tab=${tab}`);
  }

  async function saveOverview(event: FormEvent) {
    event.preventDefault();
    if (!enquiry) return;
    setBusy(true);
    setError("");
    setConflictNotice("");
    setNotice("");
    try {
      const res = await fetch(`${base}/enquiries/${encodeURIComponent(enquiry.id)}`, {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          stage,
          priority,
          next_action: nextAction.trim() || null,
          blocker: blocker.trim() || null,
          awaiting_client: awaitingClient,
          version: enquiry.version,
        }),
      });
      if (res.status === 409) {
        setConflictNotice(
          "This enquiry was updated by someone else while you were editing. Your unsaved changes are preserved below — reload the latest version to reconcile before saving.",
        );
        return;
      }
      if (!res.ok) {
        const payload = await res.json().catch(() => null);
        throw new Error(typeof payload?.detail === "string" ? payload.detail : "Could not update enquiry.");
      }
      const updated: Enquiry = await res.json();
      setEnquiry(updated);
      setNotice("Enquiry saved.");
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Could not update enquiry.");
    } finally {
      setBusy(false);
    }
  }

  async function convertToMatter(event: FormEvent) {
    event.preventDefault();
    if (!enquiry) return;
    setBusy(true);
    setError("");
    setNotice("");
    try {
      const res = await fetch(`${base}/enquiries/${encodeURIComponent(enquiry.id)}/matter`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          reference: matterRef.trim(),
          title: matterTitle.trim(),
          responsible_user_id: matterOwner,
          handoff_note: handoffNote.trim() || null,
          enquiry_version: enquiry.version,
        }),
      });
      if (!res.ok) {
        const payload = await res.json().catch(() => null);
        throw new Error(typeof payload?.detail === "string" ? payload.detail : "Could not convert enquiry to matter.");
      }
      const created: Matter = await res.json();
      setMatter(created);
      await loadEnquiry();
      setNotice(`Converted to matter ${created.reference}.`);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Could not convert enquiry to matter.");
    } finally {
      setBusy(false);
    }
  }

  async function loadDocText(docId: string) {
    const res = await fetch(`${base}/documents/${encodeURIComponent(docId)}/text`, { cache: "no-store" });
    if (res.ok) {
      const data = await res.json();
      setDocPreviews((prev) => ({ ...prev, [docId]: data.text ?? "(No extracted text yet)" }));
    }
  }

  if (loading) return <p role="status" className="text-sm text-[#526174]">Loading case record…</p>;
  if (error && !enquiry) {
    return (
      <div className="space-y-3">
        <p role="alert" className="rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">{error}</p>
        <Link href={`${root}/enquiries`} className="text-sm font-medium text-[#1648D8] underline">
          ← Back to enquiries
        </Link>
      </div>
    );
  }
  if (!enquiry) return null;

  const canWrite = capabilities.includes("firm:enquiries:write");
  const canMatter = capabilities.includes("firm:matters:write");
  const canReview = capabilities.includes("firm:approvals:review");
  const stages: Enquiry["stage"][] = ["new", "qualified", "converted", "closed"];
  const stageIdx = stages.indexOf(enquiry.stage);

  return (
    <div className="space-y-6">
      {/* Header */}
      <section className="rounded-lg border border-[#DCE2EA] bg-white p-5 shadow-xs space-y-4">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div className="space-y-1">
            <div className="flex flex-wrap items-center gap-2 text-xs text-[#526174]">
              <Link href={`${root}/enquiries`} className="font-medium text-[#1648D8] hover:underline">
                ← Enquiries
              </Link>
              <span>·</span>
              <span>Source: {enquiry.source_channel}</span>
              <span>·</span>
              <span>v{enquiry.version}</span>
            </div>
            <h2 className="text-xl font-semibold text-[#172334]">
              {contact ? (
                <Link href={`${root}/contacts/${encodeURIComponent(contact.id)}`} className="hover:underline">
                  {contact.full_name}
                </Link>
              ) : (
                `Enquiry ${enquiry.id.slice(0, 8)}`
              )}
            </h2>
            <p className="text-xs text-[#526174]">
              {contact?.email ?? "No email"} · {contact?.phone ?? "No phone"} · Created {new Date(enquiry.created_at).toLocaleString()}
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <span className="rounded bg-[#EDF3FF] px-2.5 py-1 text-xs font-semibold uppercase text-[#1648D8]">
              {enquiry.stage}
            </span>
            <span className="rounded bg-slate-100 px-2.5 py-1 text-xs font-medium uppercase text-[#526174]">
              {enquiry.priority ?? "normal"}
            </span>
            {matter && (
              <span className="rounded border border-emerald-200 bg-emerald-50 px-2.5 py-1 text-xs font-semibold text-emerald-800">
                Matter {matter.reference} ({matter.status})
              </span>
            )}
          </div>
        </div>

        {/* Stage Progress */}
        <div className="grid grid-cols-4 gap-2 pt-2 border-t border-slate-100">
          {stages.map((s, idx) => (
            <div
              key={s}
              className={`rounded px-2.5 py-1.5 text-center text-xs font-medium capitalize ${
                idx === stageIdx
                  ? "bg-[#EDF3FF] text-[#1648D8] font-semibold border border-[#1648D8]/30"
                  : idx < stageIdx
                    ? "bg-emerald-50 text-emerald-800"
                    : "bg-slate-50 text-[#526174]"
              }`}
            >
              {idx < stageIdx ? "✓ " : ""}{s}
            </div>
          ))}
        </div>

        {/* 6 Casework Tabs */}
        <nav aria-label="Enquiry views" className="flex flex-wrap gap-1 border-t border-[#DCE2EA] pt-3">
          {TABS.map((tab) => (
            <button
              key={tab.id}
              type="button"
              onClick={() => switchTab(tab.id)}
              className={`rounded-md px-3 py-1.5 text-xs font-semibold transition ${
                activeTab === tab.id
                  ? "bg-[#172334] text-white"
                  : "text-[#526174] hover:bg-slate-100 hover:text-[#172334]"
              }`}
            >
              {tab.label}
            </button>
          ))}
        </nav>
      </section>

      {notice && <p role="status" className="rounded-lg border border-emerald-200 bg-emerald-50 px-4 py-2.5 text-sm text-emerald-800">{notice}</p>}
      {error && <p role="alert" className="rounded-lg border border-red-200 bg-red-50 px-4 py-2.5 text-sm text-red-700">{error}</p>}
      {conflictNotice && (
        <div role="alert" className="rounded-lg border border-amber-300 bg-amber-50 p-4 text-sm text-amber-900 flex flex-wrap items-center justify-between gap-3">
          <span>{conflictNotice}</span>
          <Button type="button" onClick={() => { setConflictNotice(""); void loadEnquiry(true); }}>
            Reload latest version
          </Button>
        </div>
      )}

      {/* 1. OVERVIEW */}
      {activeTab === "overview" && (
        <div className="grid gap-6 lg:grid-cols-12">
          <section className="lg:col-span-7 rounded-lg border border-[#DCE2EA] bg-white p-5 shadow-xs space-y-4">
            <h3 className="text-sm font-semibold text-[#172334]">Original client request</h3>
            <p className="whitespace-pre-wrap rounded border border-[#DCE2EA] bg-[#F8FAFC] p-4 text-sm text-[#172334]">
              {enquiry.original_request}
            </p>
            {(enquiry.website_source_url || enquiry.website_consent_text) && (
              <div className="rounded border border-[#DCE2EA] bg-slate-50 p-3 text-xs text-[#526174] space-y-1">
                {enquiry.website_source_url && <p>Submitted from: {enquiry.website_source_url}</p>}
                {enquiry.website_consent_text && <p>Consent captured: {enquiry.website_consent_text}</p>}
              </div>
            )}

            <form onSubmit={saveOverview} className="space-y-3 border-t border-slate-100 pt-4">
              <h3 className="text-sm font-semibold text-[#172334]">Intake triage & next action</h3>
              <div className="grid gap-3 sm:grid-cols-2">
                <div className="field">
                  <label htmlFor="enq-stage">Stage</label>
                  <select id="enq-stage" value={stage} onChange={(e) => setStage(e.target.value as Enquiry["stage"])} disabled={!canWrite}>
                    <option value="new">New</option>
                    <option value="qualified">Qualified</option>
                    <option value="converted">Converted</option>
                    <option value="closed">Closed</option>
                  </select>
                </div>
                <div className="field">
                  <label htmlFor="enq-priority">Priority</label>
                  <select id="enq-priority" value={priority} onChange={(e) => setPriority(e.target.value as NonNullable<Enquiry["priority"]>)} disabled={!canWrite}>
                    <option value="low">Low</option>
                    <option value="normal">Normal</option>
                    <option value="high">High</option>
                    <option value="urgent">Urgent</option>
                  </select>
                </div>
              </div>
              <div className="field">
                <label htmlFor="enq-next-action">Next action</label>
                <input id="enq-next-action" value={nextAction} onChange={(e) => setNextAction(e.target.value)} disabled={!canWrite} />
              </div>
              <div className="field">
                <label htmlFor="enq-blocker">Blocker / open question</label>
                <input id="enq-blocker" value={blocker} onChange={(e) => setBlocker(e.target.value)} disabled={!canWrite} />
              </div>
              <label className="flex items-center gap-2 text-sm text-[#172334]">
                <input
                  type="checkbox"
                  className="h-4 w-4 w-auto min-h-0"
                  checked={awaitingClient}
                  onChange={(e) => setAwaitingClient(e.target.checked)}
                  disabled={!canWrite}
                />
                Awaiting client response
              </label>
              {canWrite && (
                <Button variant="primary" type="submit" disabled={busy}>
                  {busy ? "Saving…" : "Save triage changes"}
                </Button>
              )}
            </form>
          </section>

          <section className="lg:col-span-5 rounded-lg border border-[#DCE2EA] bg-white p-5 shadow-xs space-y-4">
            <h3 className="text-sm font-semibold text-[#172334]">Matter handoff</h3>
            {matter ? (
              <div className="space-y-2 text-sm">
                <p><strong>Reference:</strong> {matter.reference}</p>
                <p><strong>Title:</strong> {matter.title}</p>
                <p><strong>Status:</strong> {matter.status}</p>
                {matter.handoff_note && (
                  <p className="rounded border border-[#DCE2EA] bg-[#F8FAFC] p-3 text-xs text-[#526174]">
                    {matter.handoff_note}
                  </p>
                )}
              </div>
            ) : canMatter ? (
              <form onSubmit={convertToMatter} className="space-y-3">
                <p className="text-xs text-[#526174]">
                  Qualify and convert this enquiry into a tracked legal matter with a responsible owner and reference.
                </p>
                <div className="field">
                  <label htmlFor="matter-ref">Matter reference</label>
                  <input id="matter-ref" required placeholder="MAT-2026-001" value={matterRef} onChange={(e) => setMatterRef(e.target.value)} />
                </div>
                <div className="field">
                  <label htmlFor="matter-title">Matter title</label>
                  <input id="matter-title" required placeholder="Skilled Worker Visa Application" value={matterTitle} onChange={(e) => setMatterTitle(e.target.value)} />
                </div>
                <div className="field">
                  <label htmlFor="matter-owner">Responsible lawyer</label>
                  <select id="matter-owner" value={matterOwner} onChange={(e) => setMatterOwner(e.target.value)} required>
                    {assignees.map((a) => (
                      <option key={a.user_id} value={a.user_id}>{a.name}</option>
                    ))}
                  </select>
                </div>
                <div className="field">
                  <label htmlFor="matter-handoff">Handoff note</label>
                  <textarea id="matter-handoff" rows={2} value={handoffNote} onChange={(e) => setHandoffNote(e.target.value)} />
                </div>
                <Button variant="primary" type="submit" disabled={busy}>
                  {busy ? "Converting…" : "Convert to matter"}
                </Button>
              </form>
            ) : (
              <p className="text-xs text-[#526174]">A lawyer or admin must convert qualified enquiries to a matter.</p>
            )}
          </section>
        </div>
      )}

      {/* 2. CONVERSATION */}
      {activeTab === "conversation" && (
        <section className="rounded-lg border border-[#DCE2EA] bg-white p-5 shadow-xs space-y-4">
          <div className="flex items-center justify-between">
            <h3 className="text-sm font-semibold text-[#172334]">Conversation history</h3>
            <Link href={`${root}/inbox`} className="text-xs font-medium text-[#1648D8] underline">
              Open full WhatsApp Inbox →
            </Link>
          </div>
          {conversations.length === 0 ? (
            <p className="text-sm text-[#526174]">No WhatsApp conversation linked to this contact yet.</p>
          ) : (
            <ul className="space-y-2.5">
              {messages.map((m) => (
                <li
                  key={m.id}
                  className={`rounded-lg border p-3 text-sm ${
                    m.direction === "outbound"
                      ? "border-blue-200 bg-[#EDF3FF]"
                      : "border-[#DCE2EA] bg-[#F8FAFC]"
                  }`}
                >
                  <div className="flex items-center justify-between text-xs text-[#526174]">
                    <span className="font-semibold uppercase">{m.direction}</span>
                    <span>{m.delivery_status} · {new Date(m.created_at).toLocaleString()}</span>
                  </div>
                  <p className="mt-1 whitespace-pre-wrap text-[#172334]">{m.body ?? "(Media / attachment)"}</p>
                </li>
              ))}
            </ul>
          )}
        </section>
      )}

      {/* 3. DOCUMENTS */}
      {activeTab === "documents" && (
        <FirmDocuments
          firmId={firmId}
          records={{
            enquiry: [{ id: enquiry.id, label: `Enquiry · ${contact?.full_name ?? enquiry.id.slice(0, 8)}` }],
            contact: contact ? [{ id: contact.id, label: contact.full_name }] : [],
            matter: matter ? [{ id: matter.id, label: `${matter.reference} · ${matter.title}` }] : [],
          }}
          canUpload={canWrite}
          canRestrict={canReview}
        />
      )}

      {/* 4. CASE BRIEF */}
      {activeTab === "brief" && (
        <section className="rounded-lg border border-[#DCE2EA] bg-white p-6 shadow-xs space-y-5">
          <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[#DCE2EA] pb-4">
            <div>
              <h3 className="text-base font-semibold text-[#172334]">Lawyer-ready case brief</h3>
              <p className="text-xs text-[#526174]">
                {firm?.name} · Distinguishes client statements, document extracts, staff verifications, and open questions.
              </p>
            </div>
            <div className="flex gap-2">
              <Button type="button" onClick={() => window.print()}>Print / Save PDF</Button>
              <Button variant="primary" type="button" onClick={() => switchTab("review")}>Draft follow-up →</Button>
            </div>
          </div>

          <div className="space-y-3">
            <h4 className="text-xs font-semibold uppercase tracking-wider text-[#526174]">Sourced fact ledger</h4>
            <div className="rounded border border-[#DCE2EA] bg-[#F8FAFC] p-3 text-sm space-y-1">
              <span className="inline-block rounded bg-blue-100 px-1.5 py-0.5 text-[10px] font-semibold uppercase text-[#1648D8]">
                Client stated
              </span>
              <p className="text-[#172334]">{enquiry.original_request}</p>
              <p className="text-xs text-[#526174]">
                Source: {enquiry.source_channel} intake · {new Date(enquiry.created_at).toLocaleString()}
              </p>
            </div>

            {documents.map((doc) => (
              <div key={doc.id} className="rounded border border-[#DCE2EA] bg-[#F8FAFC] p-3 text-sm space-y-2">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div>
                    <span className="mr-2 inline-block rounded bg-emerald-100 px-1.5 py-0.5 text-[10px] font-semibold uppercase text-emerald-800">
                      Document says
                    </span>
                    <span className="font-medium text-[#172334]">{doc.filename}</span>
                    <span className="ml-2 text-xs text-[#526174]">
                      v{doc.version ?? 1} · scan: {doc.scan_status ?? "pending"} · {doc.sensitivity ?? "internal"}
                    </span>
                  </div>
                  <div className="flex gap-2">
                    <button
                      type="button"
                      onClick={() => void loadDocText(doc.id)}
                      className="text-xs font-medium text-[#1648D8] underline"
                    >
                      Inspect extracted text
                    </button>
                    <a
                      href={`${base}/documents/${encodeURIComponent(doc.id)}/download`}
                      className="text-xs font-medium text-[#172334] underline"
                    >
                      Download
                    </a>
                  </div>
                </div>
                {docPreviews[doc.id] && (
                  <pre className="max-h-40 overflow-auto rounded border border-[#DCE2EA] bg-white p-2.5 text-xs text-[#172334] whitespace-pre-wrap">
                    {docPreviews[doc.id]}
                  </pre>
                )}
              </div>
            ))}

            {enquiry.next_action && (
              <div className="rounded border border-[#DCE2EA] bg-[#F8FAFC] p-3 text-sm space-y-1">
                <span className="inline-block rounded bg-slate-200 px-1.5 py-0.5 text-[10px] font-semibold uppercase text-[#172334]">
                  Staff verified
                </span>
                <p className="text-[#172334]">Next action: {enquiry.next_action}</p>
              </div>
            )}

            {(enquiry.blocker || enquiry.awaiting_client || documents.length === 0) && (
              <div className="rounded border border-amber-200 bg-amber-50 p-3 text-sm space-y-1">
                <span className="inline-block rounded bg-amber-200 px-1.5 py-0.5 text-[10px] font-semibold uppercase text-amber-900">
                  Unknown / Open
                </span>
                <p className="text-amber-950">
                  {enquiry.blocker || (documents.length === 0 ? "No supporting documents uploaded yet." : "Awaiting client confirmation.")}
                </p>
              </div>
            )}
          </div>
        </section>
      )}

      {/* 5. REVIEW */}
      {activeTab === "review" && (
        <FirmFollowup
          firmId={firmId}
          enquiries={[{ id: enquiry.id, original_request: enquiry.original_request, version: enquiry.version, stage: enquiry.stage }]}
          canReview={canReview}
        />
      )}

      {/* 6. ACTIVITY */}
      {activeTab === "activity" && (
        <section className="rounded-lg border border-[#DCE2EA] bg-white p-5 shadow-xs space-y-3">
          <h3 className="text-sm font-semibold text-[#172334]">Activity timeline</h3>
          {timeline.length === 0 ? (
            <p className="text-sm text-[#526174]">No timeline events recorded yet.</p>
          ) : (
            <ul className="divide-y divide-slate-100">
              {timeline.map((ev) => (
                <li key={ev.id} className="py-3 text-sm">
                  <div className="flex items-center justify-between text-xs text-[#526174]">
                    <span className="font-semibold uppercase">{ev.kind}</span>
                    <span>{new Date(ev.created_at).toLocaleString()}</span>
                  </div>
                  <p className="mt-1 text-[#172334]">{ev.summary}</p>
                  {ev.actor_name && <p className="text-xs text-[#526174]">By {ev.actor_name}</p>}
                </li>
              ))}
            </ul>
          )}
        </section>
      )}
    </div>
  );
}
