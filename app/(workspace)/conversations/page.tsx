"use client";

import { useEffect, useState, Suspense } from "react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { useStaff } from "../../components/staff-gate";
import { StatusBadge } from "../../components/ui/status-badge";
import { dateTime, request } from "../../lib/crm";

interface ThreadSummary {
  id: string;
  enquiry_id: string | null;
  status: string;
  assigned_user_id: string | null;
  assigned_name: string | null;
  contact_name: string | null;
  display_id: string | null;
  stage: string | null;
  next_action: string | null;
  last_message: string | null;
  unread_count: number;
  updated_at: string;
}

interface MessageItem {
  id: string;
  direction: "inbound" | "outbound";
  kind: "text" | "document" | "image";
  body: string;
  state: string;
  created_at: string;
  attachment?: { file_name: string; id: string };
}

export default function ConversationsPage() {
  return (
    <Suspense fallback={<div className="p-8 text-center text-xs text-gray-500">Loading inbox…</div>}>
      <ConversationsContent />
    </Suspense>
  );
}

function ConversationsContent() {
  const searchParams = useSearchParams();
  const { profile } = useStaff();

  const activeThreadId = searchParams.get("thread");

  const [threads, setThreads] = useState<ThreadSummary[]>([]);
  const [selectedThread, setSelectedThread] = useState<ThreadSummary | null>(null);
  const [messages, setMessages] = useState<MessageItem[]>([]);
  const [filter, setFilter] = useState<"all" | "unread" | "mine" | "staff">("all");
  const [search, setSearch] = useState("");
  const [replyText, setReplyText] = useState("");
  const [sending, setSending] = useState(false);
  const [loading, setLoading] = useState(true);

  // Load thread list
  useEffect(() => {
    async function loadThreads() {
      try {
        setLoading(true);
        const list = await request<ThreadSummary[]>("/api/agent-control/conversations");
        setThreads(list);
        if (list.length > 0) {
          const match = activeThreadId
            ? list.find((t) => t.id === activeThreadId) || list[0]
            : list[0];
          setSelectedThread(match);
        }
      } catch {
        // Fallback or empty
      } finally {
        setLoading(false);
      }
    }
    void loadThreads();
  }, [activeThreadId]);

  // Load messages for selected thread
  useEffect(() => {
    if (!selectedThread) return;
    async function loadMessages() {
      try {
        const msgs = await request<MessageItem[]>(
          `/api/agent-control/conversations/${selectedThread?.id}/messages`
        );
        setMessages(msgs);
      } catch {
        setMessages([]);
      }
    }
    void loadMessages();
  }, [selectedThread]);

  // Takeover handler
  async function handleTakeover() {
    if (!selectedThread) return;
    try {
      await request(`/api/agent-control/conversations/${selectedThread.id}/handoff`, undefined, {
        method: "POST",
      });
      setSelectedThread({ ...selectedThread, status: "human" });
    } catch {
      alert("Failed to take over conversation.");
    }
  }

  // Release handler
  async function handleRelease() {
    if (!selectedThread) return;
    try {
      await request(`/api/agent-control/conversations/${selectedThread.id}/release`, undefined, {
        method: "POST",
      });
      setSelectedThread({ ...selectedThread, status: "open" });
    } catch {
      alert("Failed to release conversation to assistant.");
    }
  }

  // Send staff reply
  async function handleSendReply(e: React.FormEvent) {
    e.preventDefault();
    if (!selectedThread || !replyText.trim()) return;

    setSending(true);
    try {
      await request(`/api/agent-control/conversations/${selectedThread.id}/reply`, undefined, {
        method: "POST",
        body: JSON.stringify({
          body: replyText.trim(),
          request_id: crypto.randomUUID(),
        }),
      });

      // Optimistically append message
      setMessages((prev) => [
        ...prev,
        {
          id: `local-${Date.now()}`,
          direction: "outbound",
          kind: "text",
          body: replyText.trim(),
          state: "sent",
          created_at: new Date().toISOString(),
        },
      ]);
      setReplyText("");
    } catch (err: unknown) {
      alert(err instanceof Error ? err.message : "Failed to send message.");
    } finally {
      setSending(false);
    }
  }

  // Filter threads
  const filteredThreads = threads.filter((t) => {
    if (filter === "unread" && t.unread_count === 0) return false;
    if (filter === "mine" && t.assigned_user_id !== profile.id) return false;
    if (filter === "staff" && t.status !== "human") return false;
    if (search.trim()) {
      const q = search.toLowerCase();
      return (
        t.contact_name?.toLowerCase().includes(q) ||
        t.display_id?.toLowerCase().includes(q) ||
        t.last_message?.toLowerCase().includes(q)
      );
    }
    return true;
  });

  return (
    <div className="flex h-[calc(100vh-52px)] overflow-hidden bg-white">
      {/* COLUMN 1: THREAD LIST (~300px) */}
      <div className="w-80 border-r border-[#DCE2EA] flex flex-col flex-shrink-0 bg-white">
        {/* Header & Search */}
        <div className="p-3 border-b border-[#DCE2EA] space-y-2 bg-[#F8FAFC]">
          <div className="flex items-center justify-between">
            <h1 className="text-sm font-bold text-[#172334]">Inbox Threads</h1>
            <span className="text-[10px] font-bold bg-[#EDF3FF] text-[#1648D8] px-1.5 py-0.5 rounded">
              {threads.length} total
            </span>
          </div>

          <div className="relative">
            <input
              type="text"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search conversations…"
              className="w-full h-7 pl-7 pr-2 text-xs border border-[#CBD5E1] rounded bg-white placeholder-gray-400 focus:outline-none focus:ring-1 focus:ring-[#1648D8]"
            />
            <svg
              className="w-3.5 h-3.5 text-gray-400 absolute left-2 top-2"
              fill="none"
              viewBox="0 0 24 24"
              stroke="currentColor"
            >
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M21 21l-6-6m2-5a7 7 0 11-14 0 7 7 0 0114 0z" />
            </svg>
          </div>

          {/* Filter Chips */}
          <div className="flex items-center gap-1 text-[11px]">
            {(["all", "unread", "mine", "staff"] as const).map((f) => (
              <button
                key={f}
                onClick={() => setFilter(f)}
                className={`px-2 py-0.5 rounded capitalize transition-colors ${
                  filter === f
                    ? "bg-[#1648D8] text-white font-medium"
                    : "text-[#526174] hover:bg-gray-200"
                }`}
              >
                {f === "staff" ? "Needs Staff" : f}
              </button>
            ))}
          </div>
        </div>

        {/* Thread Rows Scroll */}
        <div className="flex-1 overflow-y-auto divide-y divide-[#DCE2EA]">
          {loading ? (
            <div className="p-6 text-center text-xs text-[#526174]">
              Loading threads…
            </div>
          ) : filteredThreads.length === 0 ? (
            <div className="p-6 text-center text-xs text-[#526174]">
              No conversations found.
            </div>
          ) : (
            filteredThreads.map((t) => {
              const isSelected = selectedThread?.id === t.id;
              return (
                <div
                  key={t.id}
                  onClick={() => setSelectedThread(t)}
                  className={`p-3 cursor-pointer transition-colors text-xs ${
                    isSelected ? "bg-[#EDF3FF]/70 border-l-3 border-[#1648D8]" : "hover:bg-[#F8FAFC]"
                  }`}
                >
                  <div className="flex items-center justify-between mb-1">
                    <span className="font-semibold text-[#172334] truncate max-w-[170px]">
                      {t.contact_name || "Direct Client"}
                    </span>
                    <span className="text-[10px] text-[#526174] whitespace-nowrap">
                      {dateTime(t.updated_at)}
                    </span>
                  </div>

                  <div className="flex items-center gap-1.5 mb-1 text-[10px]">
                    <span className="font-semibold text-[#1648D8]">{t.display_id}</span>
                    {t.status === "human" && (
                      <span className="bg-amber-100 text-amber-800 px-1 py-0.2 rounded font-bold">
                        Staff
                      </span>
                    )}
                    {t.unread_count > 0 && (
                      <span className="ml-auto w-4 h-4 rounded-full bg-[#1648D8] text-white text-[10px] font-bold flex items-center justify-center">
                        {t.unread_count}
                      </span>
                    )}
                  </div>

                  <p className="text-[11px] text-[#526174] line-clamp-1">
                    {t.last_message || "No message preview"}
                  </p>
                </div>
              );
            })
          )}
        </div>
      </div>

      {/* COLUMN 2: CONVERSATION PANE (Center) */}
      <div className="flex-1 flex flex-col min-w-0 bg-[#F5F7FA]">
        {selectedThread ? (
          <>
            {/* Thread Header */}
            <div className="h-[52px] px-6 bg-white border-b border-[#DCE2EA] flex items-center justify-between flex-shrink-0">
              <div className="flex items-center gap-3">
                <div className="w-8 h-8 rounded-full bg-[#1648D8] text-white font-bold text-xs flex items-center justify-center">
                  {(selectedThread.contact_name || "C")[0]}
                </div>
                <div>
                  <div className="flex items-center gap-2">
                    <span className="font-bold text-xs text-[#172334]">
                      {selectedThread.contact_name}
                    </span>
                    <span className="text-xs text-[#1648D8] font-semibold">
                      {selectedThread.display_id}
                    </span>
                  </div>
                  <div className="flex items-center gap-2 text-[10px] text-[#526174]">
                    <span
                      className={`inline-block w-1.5 h-1.5 rounded-full ${
                        selectedThread.status === "human" ? "bg-amber-500" : "bg-emerald-500"
                      }`}
                    />
                    <span>
                      {selectedThread.status === "human"
                        ? "Staff handling (Automation paused)"
                        : "Assistant handling"}
                    </span>
                  </div>
                </div>
              </div>

              {/* Takeover Actions */}
              <div className="flex items-center gap-2">
                {selectedThread.status === "human" ? (
                  <button
                    onClick={handleRelease}
                    className="px-3 py-1.5 rounded border border-[#DCE2EA] bg-white text-xs font-semibold text-[#526174] hover:bg-gray-50 transition-colors"
                  >
                    Return to Assistant
                  </button>
                ) : (
                  <button
                    onClick={handleTakeover}
                    className="px-3 py-1.5 rounded bg-amber-500 text-white text-xs font-semibold hover:bg-amber-600 transition-colors shadow-xs"
                  >
                    Take Over Conversation
                  </button>
                )}
              </div>
            </div>

            {/* Quick Action Chips (Inspired by Dexkor Reference) */}
            <div className="px-6 py-2 bg-[#F8FAFC] border-b border-[#DCE2EA] flex items-center gap-2 text-xs">
              <span className="text-[10px] font-bold uppercase text-[#526174]">
                Quick Actions:
              </span>
              <button
                onClick={() => setReplyText("Thank you for your message. We have received your documents and will provide preliminary advice shortly.")}
                className="px-2 py-0.5 rounded bg-white border border-[#CBD5E1] text-[#172334] hover:border-[#1648D8] text-[11px] transition-colors"
              >
                Acknowledge Receipt
              </button>
              <button
                onClick={() => setReplyText("Could you please provide a high-resolution scan of page 2 so our partners can complete their assessment?")}
                className="px-2 py-0.5 rounded bg-white border border-[#CBD5E1] text-[#172334] hover:border-[#1648D8] text-[11px] transition-colors"
              >
                Request Clearer Scan
              </button>
              {selectedThread.enquiry_id && (
                <Link
                  href={`/enquiries/${selectedThread.enquiry_id}`}
                  className="px-2 py-0.5 rounded bg-white border border-[#1648D8] text-[#1648D8] text-[11px] font-semibold hover:bg-[#EDF3FF] transition-colors ml-auto"
                >
                  Open Canonical Record →
                </Link>
              )}
            </div>

            {/* Message Flow */}
            <div className="flex-1 overflow-y-auto p-6 space-y-4">
              {messages.length === 0 ? (
                <div className="h-full flex items-center justify-center text-xs text-[#526174]">
                  No messages in this conversation.
                </div>
              ) : (
                messages.map((m) => {
                  const isInbound = m.direction === "inbound";
                  return (
                    <div
                      key={m.id}
                      className={`flex flex-col ${isInbound ? "items-start" : "items-end"}`}
                    >
                      <div
                        className={`max-w-[70%] rounded-lg p-3 text-xs leading-relaxed shadow-xs ${
                          isInbound
                            ? "bg-white text-[#172334] border border-[#DCE2EA]"
                            : "bg-[#1648D8] text-white"
                        }`}
                      >
                        <p>{m.body}</p>
                      </div>
                      <div className="flex items-center gap-2 mt-1 text-[10px] text-[#526174]">
                        <span>{dateTime(m.created_at)}</span>
                        {!isInbound && (
                          <span className="font-semibold text-gray-500">
                            · {m.state}
                          </span>
                        )}
                      </div>
                    </div>
                  );
                })
              )}
            </div>

            {/* Composer */}
            <div className="p-4 bg-white border-t border-[#DCE2EA]">
              <form onSubmit={handleSendReply} className="space-y-2">
                <textarea
                  rows={3}
                  value={replyText}
                  onChange={(e) => setReplyText(e.target.value)}
                  placeholder={
                    selectedThread.status === "human"
                      ? "Type verified staff response to send to WhatsApp recipient…"
                      : "Take over conversation to send custom staff replies…"
                  }
                  className="w-full text-xs p-3 border border-[#CBD5E1] rounded focus:ring-1 focus:ring-[#1648D8]"
                />
                <div className="flex items-center justify-between text-xs">
                  <span className="text-[11px] text-[#526174]">
                    Replies are dispatched via Meta Cloud API to verified recipient.
                  </span>
                  <button
                    type="submit"
                    disabled={sending || !replyText.trim()}
                    className="px-4 py-1.5 rounded bg-[#1648D8] text-white font-medium hover:bg-[#1039B2] disabled:opacity-50 transition-colors shadow-xs"
                  >
                    {sending ? "Sending…" : "Send Reply"}
                  </button>
                </div>
              </form>
            </div>
          </>
        ) : (
          <div className="h-full flex items-center justify-center text-xs text-[#526174]">
            Select a conversation from the left to view messages.
          </div>
        )}
      </div>

      {/* COLUMN 3: CONTEXT PANE (~300px Right Column per Dexkor Reference) */}
      {selectedThread && (
        <div className="w-80 border-l border-[#DCE2EA] bg-[#F8FAFC] flex flex-col flex-shrink-0 p-5 overflow-y-auto space-y-5 text-xs">
          {/* Contact Details */}
          <div>
            <h2 className="text-xs font-bold uppercase tracking-wider text-[#526174] mb-2">
              Contact Profile
            </h2>
            <div className="bg-white p-3.5 rounded border border-[#DCE2EA] shadow-2xs space-y-2">
              <div>
                <span className="text-[#526174] text-[11px] block">Full Name</span>
                <span className="font-bold text-[#172334] text-sm">
                  {selectedThread.contact_name}
                </span>
              </div>
              <div>
                <span className="text-[#526174] text-[11px] block">Relationship</span>
                <span className="font-semibold text-emerald-700 bg-emerald-50 px-1.5 py-0.2 rounded border border-emerald-200 text-[10px]">
                  Prospective Client
                </span>
              </div>
            </div>
          </div>

          {/* Enquiry Summary */}
          <div>
            <h2 className="text-xs font-bold uppercase tracking-wider text-[#526174] mb-2">
              Enquiry Summary
            </h2>
            <div className="bg-white p-3.5 rounded border border-[#DCE2EA] shadow-2xs space-y-2.5">
              <div>
                <span className="text-[#526174] text-[11px] block">Reference</span>
                <span className="font-bold text-[#1648D8]">
                  {selectedThread.display_id}
                </span>
              </div>
              <div>
                <span className="text-[#526174] text-[11px] block">Stage</span>
                <StatusBadge status={selectedThread.stage || "new"} size="sm" />
              </div>
              <div>
                <span className="text-[#526174] text-[11px] block">Next Action</span>
                <span className="text-[#172334] font-medium leading-tight block">
                  {selectedThread.next_action || "None scheduled"}
                </span>
              </div>
            </div>
          </div>

          {/* Connected Work Links */}
          <div>
            <h2 className="text-xs font-bold uppercase tracking-wider text-[#526174] mb-2">
              System Connections
            </h2>
            <div className="space-y-2">
              <div className="p-3 bg-white rounded border border-[#DCE2EA] shadow-2xs flex items-center justify-between">
                <span className="font-medium text-[#172334]">Asana Work Task</span>
                <span className="text-[10px] font-bold text-emerald-700 bg-emerald-50 px-1 rounded">
                  Connected
                </span>
              </div>
              <div className="p-3 bg-white rounded border border-[#DCE2EA] shadow-2xs flex items-center justify-between">
                <span className="font-medium text-[#172334]">SharePoint Vault</span>
                <span className="text-[10px] font-bold text-emerald-700 bg-emerald-50 px-1 rounded">
                  Verified
                </span>
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
