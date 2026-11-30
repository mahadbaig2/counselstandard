"use client";

import { useEffect, useRef, useState } from "react";
import { staffHeaders } from "../lib/auth";
import { request, label } from "../lib/crm";
import "./whatsapp-inbox.css";

type Thread = { id: string; contact_name?: string; display_id?: string; status: string; updated_at: string;
  assigned_user_id?: string; assigned_name?: string; unread_count?: number; last_message?: string; next_action?: string; stage?: string };
type Message = { id: string; direction: string; body: string | null; state: string; created_at: string; kind?: string; attachment?: { filename: string; mime_type: string; url: string } };
type Escalation = { id: string; conversation_id: string; draft: string; kind: string };
const time = (value: string) => new Date(value).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
const initials = (name?: string) => (name || "Unknown contact").split(" ").slice(0, 2).map((part) => part[0]).join("").toUpperCase();

export function WhatsAppInbox({ userId, revision, canAssign, canApprove, enquiryId }: {
  userId: string; revision: number; canAssign: boolean; canApprove: boolean; enquiryId?: string;
}) {
  const [threads, setThreads] = useState<Thread[]>([]);
  const [selected, setSelected] = useState<string | null>(null);
  const [loaded, setLoaded] = useState<string | null>(null);
  const [messages, setMessages] = useState<Message[]>([]);
  const [approvals, setApprovals] = useState<Escalation[]>([]);
  const [query, setQuery] = useState("");
  const [filter, setFilter] = useState("all");
  const [drafts, setDrafts] = useState<Record<string, string>>({});
  const [refresh, setRefresh] = useState(0);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [retryConfirmation, setRetryConfirmation] = useState<string | null>(null);
  const [mobileChat, setMobileChat] = useState(false);
  const [details, setDetails] = useState(false);
  const [listReady, setListReady] = useState(false);
  const cache = useRef<Record<string, Message[]>>({});
  const sends = useRef<Record<string, { body: string; id: string }>>({});
  const bottom = useRef<HTMLDivElement>(null);
  const log = useRef<HTMLDivElement>(null);
  const nearBottom = useRef(true);

  useEffect(() => {
    const controller = new AbortController();
    const source = enquiryId
      ? request<Thread | null>(`/api/agent-control/enquiries/${enquiryId}/conversation`, userId, { signal: controller.signal }).then((item) => item ? [item] : [])
      : request<Thread[]>("/api/agent-control/conversations", userId, { signal: controller.signal });
    source.then((items) => { if (controller.signal.aborted) return; setThreads(items); setListReady(true); setSelected((old) => items.some((item) => item.id === old) ? old : items[0]?.id ?? null); })
      .catch(() => { if (!controller.signal.aborted) setError("Chats could not be refreshed. Try again."); });
    if (canApprove) request<Escalation[]>("/api/agent-control/approvals", userId, { signal: controller.signal })
      .then(setApprovals).catch(() => {});
    return () => controller.abort();
  }, [userId, revision, refresh, canApprove, enquiryId]);

  useEffect(() => {
    const timer = setInterval(() => { if (document.visibilityState === "visible") setRefresh((n) => n + 1); }, 5000);
    const focus = () => setRefresh((n) => n + 1);
    window.addEventListener("focus", focus);
    return () => { clearInterval(timer); window.removeEventListener("focus", focus); };
  }, []);

  useEffect(() => {
    if (!selected) return;
    const controller = new AbortController();
    request<Message[]>(`/api/agent-control/conversations/${selected}/messages`, userId, { signal: controller.signal })
      .then((items) => { if (controller.signal.aborted) return; cache.current[`${userId}:${selected}`] = items; setMessages(items); setLoaded(selected); })
      .catch(() => { if (!controller.signal.aborted) setError("Messages could not be refreshed. Try again."); });
    return () => controller.abort();
  }, [selected, userId, refresh]);

  const lastInbound = loaded === selected ? messages.filter((m) => m.direction === "inbound").at(-1)?.id : undefined;
  useEffect(() => {
    if (!selected || !lastInbound || document.visibilityState !== "visible" || (window.innerWidth <= 760 && !mobileChat && !enquiryId)) return;
    const controller = new AbortController();
    request(`/api/agent-control/conversations/${selected}/read`, userId, { method: "POST", signal: controller.signal,
      body: JSON.stringify({ message_id: lastInbound }) })
      .then(() => setThreads((items) => items.map((item) => item.id === selected ? { ...item, unread_count: 0 } : item)))
      .catch(() => {});
    return () => controller.abort();
  }, [selected, lastInbound, userId, mobileChat, enquiryId]);

  useEffect(() => { if (nearBottom.current && log.current) log.current.scrollTop = log.current.scrollHeight; }, [messages, selected]);

  function choose(id: string) {
    const items = cache.current[`${userId}:${id}`];
    setMessages(items || []); setLoaded(items ? id : null); setSelected(id); setError("");
    setMobileChat(true); nearBottom.current = true;
  }
  async function openAttachment(item: Message, download: boolean) {
    if (!item.attachment || busy) return;
    const tab = download ? null : window.open("", "_blank");
    if (tab) { tab.opener = null; tab.document.title = "Opening attachment…"; }
    setBusy(true); setError("");
    try {
      const response = await fetch(item.attachment.url, { headers: await staffHeaders(userId), cache: "no-store" });
      if (!response.ok) throw new Error("The original file could not be opened. Please retry or ask the sender to resend it.");
      const url = URL.createObjectURL(await response.blob());
      if (download) {
        const link = document.createElement("a"); link.href = url; link.download = item.attachment.filename;
        document.body.appendChild(link); link.click(); link.remove();
      } else if (tab) tab.location.replace(url);
      else { URL.revokeObjectURL(url); throw new Error("Allow pop-ups to open the attachment, or use Download."); }
      window.setTimeout(() => URL.revokeObjectURL(url), 60000);
    } catch (cause) { tab?.close(); setError(cause instanceof Error ? cause.message : "Could not open the attachment."); }
    finally { setBusy(false); }
  }
  async function action(operation: "handoff" | "release") {
    if (!selected) return;
    setBusy(true); setError("");
    try {
      await request(`/api/agent-control/conversations/${selected}/${operation}`, userId, { method: "POST" });
      setThreads((items) => items.map((item) => item.id === selected ? { ...item, status: operation === "handoff" ? "human" : "open", assigned_user_id: userId } : item));
      setRefresh((n) => n + 1);
    } catch (cause) { setError(cause instanceof Error ? cause.message : "Could not update this chat."); }
    finally { setBusy(false); }
  }
  async function send() {
    if (!selected || !drafts[selected]?.trim() || busy) return;
    const id = selected, body = drafts[id].trim();
    // Keep the key after an ambiguous network failure; retry cannot send twice.
    if (sends.current[id]?.body !== body) sends.current[id] = { body, id: crypto.randomUUID() };
    setBusy(true); setError("");
    try {
      await request(`/api/agent-control/conversations/${id}/reply`, userId, { method: "POST",
        body: JSON.stringify({ body, request_id: sends.current[id].id }) });
      delete sends.current[id]; setDrafts((old) => ({ ...old, [id]: "" }));
      nearBottom.current = true; setRefresh((n) => n + 1);
    } catch (cause) { setError(cause instanceof Error ? cause.message : "Message could not be queued. Your draft is saved."); }
    finally { setBusy(false); }
  }

  async function reviewAction(path: string, body: object) {
    if (busy) return;
    setBusy(true); setError("");
    try {
      await request(path, userId, { method: "POST", body: JSON.stringify(body) });
      setRetryConfirmation(null); setRefresh((n) => n + 1);
    } catch (cause) { setError(cause instanceof Error ? cause.message : "Could not queue this message."); }
    finally { setBusy(false); }
  }

  const current = threads.find((item) => item.id === selected);
  const visible = threads.filter((item) => `${item.contact_name || ""} ${item.display_id || ""} ${item.last_message || ""}`.toLowerCase().includes(query.toLowerCase())
    && (filter !== "unread" || !!item.unread_count) && (filter !== "mine" || item.assigned_user_id === userId));
  const own = current?.status === "human" && current.assigned_user_id === userId;
  const escalations = approvals.filter((item) => item.conversation_id === selected);
  return <section className={`wa-inbox ${mobileChat ? "wa-mobile-chat" : ""} ${enquiryId ? "wa-embedded" : ""}`} aria-label="WhatsApp conversations">
    {!enquiryId && <aside className="wa-sidebar">
      <header className="wa-list-heading"><h2>Chats</h2><button aria-label="Refresh conversations" onClick={() => { setError(""); setRefresh((n) => n + 1); }}>↻</button></header>
      <div className="wa-search"><span aria-hidden="true">⌕</span><input aria-label="Search chats" placeholder="Search a name, enquiry or message" value={query} onChange={(e) => setQuery(e.target.value)} /></div>
      <div className="wa-filters">{[["all", "All"], ["unread", "Unread"], ["mine", "Assigned to me"]].map(([key, text]) => <button key={key} aria-pressed={filter === key} onClick={() => setFilter(key)}>{text}</button>)}</div>
      <div className="wa-chat-list">
        {!listReady && <p className="wa-empty" role="status">Loading chats…</p>}
        {listReady && !visible.length && <p className="wa-empty">No matching conversations.</p>}
        {visible.map((item) => <button key={item.id} className={`wa-chat ${selected === item.id ? "wa-selected" : ""}`} aria-pressed={selected === item.id} onClick={() => choose(item.id)}>
          <span className="wa-avatar" aria-hidden="true">{initials(item.contact_name)}</span>
          <span className="wa-chat-copy"><span className="wa-chat-top"><strong>{item.contact_name || "Unknown contact"}</strong><time>{time(item.updated_at)}</time></span>
            <span className="wa-chat-preview"><span>{item.last_message || item.display_id || "New conversation"}</span>{!!item.unread_count && <b aria-label={`${item.unread_count} unread messages`}>{item.unread_count}</b>}</span>
            <small>{item.status === "human" ? `Staff · ${item.assigned_name || "Assigned"}` : "Assistant active"}</small>
          </span>
        </button>)}
      </div>
      <footer className="wa-sidebar-footer">Counsel Standard · WhatsApp conversations</footer>
    </aside>}
    <div className="wa-main">
      <header className="wa-thread-header">
        {!enquiryId && <button className="wa-back" aria-label="Back to chats" onClick={() => setMobileChat(false)}>‹</button>}
        <span className="wa-avatar" aria-hidden="true">{initials(current?.contact_name)}</span>
        <div className="wa-header-copy"><h3>{current?.contact_name || "Select a conversation"}</h3><p>{current?.status === "human" ? "Staff handling · automatic replies paused" : "Automated assistant · staff can take over"}</p></div>
        <button aria-label="Show enquiry details" aria-expanded={details} onClick={() => setDetails(!details)}>ⓘ</button>
      </header>
      <div className="wa-status-bar">{current?.display_id && <span>{current.display_id}</span>}
        {selected && canAssign && <button disabled={busy} onClick={() => void action(own ? "release" : "handoff")}>{own ? "Return to assistant" : "Take over conversation"}</button>}
      </div>
      {error && <p className="wa-error" role="alert">{error} <button onClick={() => { setError(""); setRefresh((n) => n + 1); }}>Retry refresh</button></p>}
      <div className="wa-messages" ref={log} role="log" aria-label="Conversation timeline" aria-busy={!!selected && loaded !== selected}
        onScroll={() => { if (log.current) nearBottom.current = log.current.scrollHeight - log.current.scrollTop - log.current.clientHeight < 100; }}>
        {selected && loaded !== selected ? <p className="wa-day" role="status">Loading messages…</p> : messages.map((item, index) => {
          const day = new Date(item.created_at).toLocaleDateString([], { day: "numeric", month: "long", year: "numeric" });
          const previousDay = index ? new Date(messages[index - 1].created_at).toLocaleDateString([], { day: "numeric", month: "long", year: "numeric" }) : null;
          return <div key={item.id} className="wa-message-group">{day !== previousDay && <div className="wa-day">{day}</div>}
            <article className={`wa-bubble wa-${item.direction}`} aria-label={`${label(item.direction)} message`}>
              {item.attachment && <div className="wa-attachment">
                <span aria-hidden="true">{item.kind === "image" ? "▧" : "▤"}</span>
                <strong>{item.attachment.filename}</strong>
                <div className="wa-message-actions">
                  <button disabled={busy} onClick={() => void openAttachment(item, false)}>Open</button>
                  <button disabled={busy} onClick={() => void openAttachment(item, true)}>Download</button>
                </div>
              </div>}
              {item.body && <p>{item.body}</p>}
              {!item.body && !item.attachment && <p>Attachment received</p>}<div className="wa-message-meta"><time>{time(item.created_at)}</time>
                {item.direction === "outbound" && <span className={item.state === "read" ? "wa-read" : ""} title={label(item.state)} aria-label={label(item.state)}>
                  {item.state === "read" || item.state === "delivered" ? "✓✓" : item.state === "sent" ? "✓" : item.state === "approved" ? "◷ Queued" : item.state === "review" ? "Delivery uncertain" : item.state === "failed" ? "Not sent" : label(item.state)}
                </span>}</div>
              {canApprove && item.direction === "outbound" && ["review", "failed"].includes(item.state) && <div className="wa-message-actions">
                {retryConfirmation === item.id ? <><small>Check the recipient’s chat first. Retrying an uncertain delivery may send a duplicate.</small>
                  <button disabled={busy} onClick={() => void reviewAction(`/api/agent-control/conversations/${selected}/messages/${item.id}/retry`, { confirm_uncertain: true })}>I checked — retry send</button>
                  <button disabled={busy} onClick={() => setRetryConfirmation(null)}>Cancel</button></> :
                  <button disabled={busy} onClick={() => item.state === "review" ? setRetryConfirmation(item.id) : void reviewAction(`/api/agent-control/conversations/${selected}/messages/${item.id}/retry`, {})}>Retry send</button>}
              </div>}
            </article></div>;
        })}
        {escalations.map((item) => <article key={item.id} className="wa-bubble wa-outbound wa-review-draft" aria-label="Draft awaiting review">
          <small>{item.kind === "external_message" ? "Reply awaiting approval" : "Internal review — not a customer message"}</small>
          <p>{item.draft}</p><div className="wa-message-actions">
            <button disabled={busy} onClick={() => void reviewAction(`/api/agent-control/approvals/${item.id}/decision`, { approved: true })}>{item.kind === "external_message" ? "Approve & send" : "Approve internal draft"}</button>
            <button disabled={busy} onClick={() => void reviewAction(`/api/agent-control/approvals/${item.id}/decision`, { approved: false })}>Reject</button>
          </div></article>)}
        {listReady && loaded === selected && !messages.length && <p className="wa-day">No messages yet.</p>}
        <div ref={bottom} />
      </div>
      <form className="wa-composer" onSubmit={(event) => { event.preventDefault(); void send(); }}>
        <textarea rows={1} aria-label="Message" placeholder={own ? "Type a message" : "Take over this chat to reply"} disabled={!own || busy}
          value={selected ? drafts[selected] || "" : ""} onChange={(event) => selected && setDrafts((old) => ({ ...old, [selected]: event.target.value }))}
          onKeyDown={(event) => { if (event.key === "Enter" && !event.shiftKey && !event.nativeEvent.isComposing) { event.preventDefault(); void send(); } }} />
        <button type="submit" aria-label="Send message" disabled={!own || busy || !selected || !drafts[selected]?.trim()}>{busy ? "…" : "➤"}</button>
      </form>
      <div className={`conversation-context wa-details ${details ? "wa-details-open" : ""}`}><strong>Enquiry file</strong><span>{label(current?.stage || "new")}</span><p>{current?.next_action || "No next action recorded"}</p></div>
    </div>
  </section>;
}
