"use client";

import { useCallback, useEffect, useState, type FormEvent } from "react";
import { Button } from "../../components/ui";

type Conversation = {
  id: string;
  contact_id: string;
  contact_name: string;
  opted_out: boolean;
  wa_id: string;
  assigned_user_id: string | null;
  human_takeover: boolean;
  contact_match: string;
  last_inbound_at: string | null;
  unread_count: number;
  version: number;
};

type Message = {
  id: string;
  direction: "inbound" | "outbound";
  body: string | null;
  status: string;
  template_name: string | null;
  error: string | null;
  created_at: string;
};

type Note = { id: string; author_id: string; body: string; created_at: string };
type Thread = Conversation & { messages: Message[]; notes: Note[] };
type Template = { id: string; name: string; channel: string; approved_at: string | null; superseded: boolean };
type Member = { id: string; name: string };

export function FirmInbox({ firmId }: { firmId: string }) {
  const base = `/api/firm-workspaces/${encodeURIComponent(firmId)}`;
  const [filter, setFilter] = useState<"all" | "assigned" | "unassigned" | "unread">("all");
  const [conversations, setConversations] = useState<Conversation[] | null>(null);
  const [thread, setThread] = useState<Thread | null>(null);
  const [templates, setTemplates] = useState<Template[]>([]);
  const [members, setMembers] = useState<Member[]>([]);
  const [capabilities, setCapabilities] = useState<string[]>([]);
  const [replyBody, setReplyBody] = useState("");
  const [templateId, setTemplateId] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  const canWrite = capabilities.includes("firm:enquiries:write");

  const loadList = useCallback(async (signal?: AbortSignal) => {
    const init: RequestInit = { cache: "no-store", signal };
    const [listRes, tplRes, capRes] = await Promise.all([
      fetch(`${base}/conversations?filter=${filter}`, init),
      fetch(`${base}/templates`, init),
      fetch(`${base}/capabilities`, init),
    ]);
    if (!listRes.ok || !capRes.ok) throw new Error("Unable to load WhatsApp inbox.");
    const [rows, caps] = await Promise.all([listRes.json(), capRes.json()]);
    const tplRows = tplRes.ok ? await tplRes.json() : [];
    let roster: Member[] = [];
    if (caps.includes("firm:enquiries:write")) {
      const mRes = await fetch(`${base}/matter-assignees`, init);
      if (mRes.ok) roster = await mRes.json();
    }
    if (!signal?.aborted) {
      setConversations(rows);
      setTemplates((tplRows as Template[]).filter(t => t.channel === "whatsapp" && t.approved_at && !t.superseded));
      setCapabilities(caps);
      setMembers(roster);
    }
  }, [base, filter]);

  useEffect(() => {
    const controller = new AbortController();
    void loadList(controller.signal).catch(cause => {
      if (!controller.signal.aborted) setError(cause instanceof Error ? cause.message : "Unable to load inbox.");
    });
    return () => controller.abort();
  }, [loadList]);

  async function openThread(id: string) {
    setError("");
    try {
      const res = await fetch(`${base}/conversations/${encodeURIComponent(id)}`, { cache: "no-store" });
      if (!res.ok) throw new Error("Unable to open conversation.");
      setThread(await res.json());
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Unable to open conversation.");
    }
  }

  async function updateConv(patch: Record<string, unknown>) {
    if (!thread) return;
    setBusy(true);
    setError("");
    try {
      const res = await fetch(`${base}/conversations/${encodeURIComponent(thread.id)}`, {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ ...patch, version: thread.version }),
      });
      const data = await res.json().catch(() => null);
      if (!res.ok) throw new Error(typeof data?.detail === "string" ? data.detail : "Unable to update conversation.");
      await openThread(thread.id);
      await loadList();
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Unable to update conversation.");
    } finally {
      setBusy(false);
    }
  }

  async function addNote(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!thread) return;
    const form = event.currentTarget;
    const body = String(new FormData(form).get("note") ?? "").trim();
    if (!body) return;
    setBusy(true);
    setError("");
    try {
      const res = await fetch(`${base}/conversations/${encodeURIComponent(thread.id)}/notes`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ body }),
      });
      if (!res.ok) throw new Error("Unable to add note.");
      form.reset();
      await openThread(thread.id);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Unable to add note.");
    } finally {
      setBusy(false);
    }
  }

  async function sendReply(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!thread) return;
    setBusy(true);
    setError("");
    setNotice("");
    try {
      const res = await fetch(`${base}/conversations/${encodeURIComponent(thread.id)}/messages`, {
        method: "POST",
        headers: { "Content-Type": "application/json", "Idempotency-Key": crypto.randomUUID() },
        body: JSON.stringify({
          version: thread.version,
          body: replyBody.trim() || null,
          template_id: templateId || null,
        }),
      });
      const data = await res.json().catch(() => null);
      if (!res.ok) throw new Error(typeof data?.detail === "string" ? data.detail : "Unable to queue message.");
      setReplyBody("");
      setTemplateId("");
      setNotice("Message queued for delivery.");
      await openThread(thread.id);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Unable to queue message.");
    } finally {
      setBusy(false);
    }
  }

  async function reconcileMessage(messageId: string) {
    if (!thread) return;
    setBusy(true);
    setError("");
    try {
      const res = await fetch(
        `${base}/conversations/${encodeURIComponent(thread.id)}/messages/${encodeURIComponent(messageId)}/reconcile`,
        { method: "POST" },
      );
      if (!res.ok) throw new Error("Unable to reconcile message status.");
      await openThread(thread.id);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Unable to reconcile message status.");
    } finally {
      setBusy(false);
    }
  }

  return <section className="space-y-4 rounded-lg border border-slate-200 bg-white p-5">
    <div className="flex flex-wrap items-center justify-between gap-2">
      <h2 className="text-lg font-semibold">WhatsApp shared inbox</h2>
      <label className="field">Filter<select aria-label="Filter conversations" value={filter} onChange={event => setFilter(event.target.value as typeof filter)}>
        <option value="all">All</option>
        <option value="assigned">Assigned to me</option>
        <option value="unassigned">Unassigned</option>
        <option value="unread">Unread</option>
      </select></label>
    </div>
    {error && <p role="alert">{error}</p>}
    {notice && <p role="status">{notice}</p>}
    {!conversations && !error && <p role="status">Loading WhatsApp conversations…</p>}
    {conversations && conversations.length === 0 && <p>No WhatsApp conversations in this view.</p>}

    <div className="grid gap-4 md:grid-cols-2">
      {conversations && conversations.length > 0 && <ul className="divide-y rounded border border-slate-200">
        {conversations.map(conv => <li key={conv.id} className="p-3">
          <button
            type="button"
            className="w-full text-left"
            onClick={() => void openThread(conv.id)}
          >
            <div className="flex items-center justify-between gap-2">
              <strong>{conv.contact_name}</strong>
              {conv.unread_count > 0 && <span className="text-xs font-semibold">{conv.unread_count} unread</span>}
            </div>
            <p className="text-xs text-slate-600">
              +{conv.wa_id} · {conv.human_takeover ? "Staff takeover" : "Automated eligible"}
              {conv.contact_match === "ambiguous" ? " · Ambiguous contact match" : ""}
            </p>
          </button>
        </li>)}
      </ul>}

      {thread && <div className="space-y-3 rounded border border-slate-200 p-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h3 className="font-semibold">{thread.contact_name} (+{thread.wa_id})</h3>
          {canWrite && <div className="flex flex-wrap gap-2">
            {thread.unread_count > 0 && (
              <Button type="button" disabled={busy} onClick={() => void updateConv({ mark_read: true })}>Mark read</Button>
            )}
            <Button type="button" disabled={busy} onClick={() => void updateConv({ human_takeover: !thread.human_takeover })}>
              {thread.human_takeover ? "Release takeover" : "Take over"}
            </Button>
          </div>}
        </div>
        {canWrite && <label className="field">Assign conversation
          <select value={thread.assigned_user_id ?? ""} disabled={busy} onChange={event => void updateConv({ assigned_user_id: event.target.value || null })}>
            <option value="">Unassigned</option>
            {members.map(m => <option key={m.id} value={m.id}>{m.name}</option>)}
          </select>
        </label>}

        <ul className="space-y-2 text-sm">
          {thread.messages.map(msg => <li key={msg.id} className="rounded border border-slate-100 p-2">
            <p className="text-xs font-medium uppercase">{msg.direction} · {msg.status}{msg.template_name ? ` · ${msg.template_name}` : ""}</p>
            <p className="whitespace-pre-wrap">{msg.body}</p>
            {msg.error && <p className="text-xs text-red-700">{msg.error}</p>}
            {canWrite && msg.status === "unknown" && (
              <Button type="button" disabled={busy} onClick={() => void reconcileMessage(msg.id)}>Mark failed & reconcile</Button>
            )}
          </li>)}
        </ul>

        {canWrite && !thread.opted_out && <form className="space-y-2 border-t pt-2" onSubmit={event => void sendReply(event)}>
          <label className="field">Approved template (required after 24h)
            <select value={templateId} onChange={event => setTemplateId(event.target.value)}>
              <option value="">Free-form reply (within 24h window)</option>
              {templates.map(tpl => <option key={tpl.id} value={tpl.id}>{tpl.name}</option>)}
            </select>
          </label>
          <label className="field">Reply message<textarea value={replyBody} onChange={event => setReplyBody(event.target.value)} rows={2} maxLength={4096} /></label>
          <Button type="submit" disabled={busy}>Send WhatsApp reply</Button>
        </form>}
        {thread.opted_out && <p role="status">This contact has opted out of messages.</p>}

        <div className="space-y-2 border-t pt-2">
          <h4 className="text-sm font-medium">Internal notes</h4>
          {thread.notes.map(note => <p key={note.id} className="text-xs text-slate-700">{note.body}</p>)}
          {canWrite && <form className="flex gap-2" onSubmit={event => void addNote(event)}>
            <input name="note" aria-label="Internal note" placeholder="Add internal note" maxLength={4000} required className="flex-1 rounded border px-2 py-1 text-sm" />
            <Button type="submit" disabled={busy}>Add note</Button>
          </form>}
        </div>
      </div>}
    </div>
  </section>;
}
