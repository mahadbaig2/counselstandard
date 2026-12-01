"use client";

import Link from "next/link";
import { useParams, usePathname } from "next/navigation";
import { useState, type FormEvent } from "react";
import { Button } from "../../components/ui";

type Citation = {
  source_type?: string;
  source_id?: string;
  title?: string;
  version?: number | string;
  excerpt?: string;
};

type AssistantMessage = {
  id: string;
  role: "user" | "assistant";
  text: string;
  citations?: Citation[];
  isError?: boolean;
};

const QUICK_PROMPTS = [
  { label: "Summarize case", prompt: "Summarize this enquiry, key facts, and current status." },
  { label: "Draft chronology", prompt: "Build a draft chronology with source links for this enquiry." },
  { label: "Missing documents", prompt: "Identify missing documents using the firm's approved checklist." },
  { label: "Draft follow-up", prompt: "Draft an administrative follow-up from the case and approved guidance." },
  { label: "Suggest next action", prompt: "Suggest a next action and explain which recorded facts support it." },
];

export function WorkspaceAssistantPanel({
  firmId,
  firmName,
  onClose,
}: {
  firmId: string;
  firmName: string;
  onClose: () => void;
}) {
  const pathname = usePathname();
  const params = useParams();
  const enquiryId = typeof params?.enquiryId === "string" ? params.enquiryId : undefined;
  const contactId = typeof params?.contactId === "string" ? params.contactId : undefined;

  const base = `/api/firm-workspaces/${encodeURIComponent(firmId)}`;
  const root = `/workspaces/${encodeURIComponent(firmId)}`;
  const scopeLabel = enquiryId
    ? `Enquiry ${enquiryId.slice(0, 8)}`
    : contactId
      ? `Contact ${contactId.slice(0, 8)}`
      : pathname?.includes("/inbox")
        ? "WhatsApp Inbox"
        : `${firmName} (Firm)`;

  const [messages, setMessages] = useState<AssistantMessage[]>([
    {
      id: "welcome",
      role: "assistant",
      text: "Ask a question about authorized firm records or approved knowledge, or use a quick action below. All AI outputs require human review before sending externally.",
    },
  ]);
  const [input, setInput] = useState("");
  const [busy, setBusy] = useState(false);

  async function askQuestion(questionText: string) {
    const trimmed = questionText.trim();
    if (!trimmed || busy) return;
    const userMsg: AssistantMessage = { id: `u-${Date.now()}`, role: "user", text: trimmed };
    setMessages((prev) => [...prev, userMsg]);
    setInput("");
    setBusy(true);
    try {
      const res = await fetch(`${base}/ai/ask`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          question: trimmed,
          enquiry_id: enquiryId ?? null,
        }),
      });
      if (!res.ok) {
        const payload = await res.json().catch(() => null);
        const detail = typeof payload?.detail === "string" ? payload.detail : "Assistant is currently unavailable.";
        setMessages((prev) => [
          ...prev,
          {
            id: `e-${Date.now()}`,
            role: "assistant",
            text: `${detail} Manual casework remains available.`,
            isError: true,
          },
        ]);
        return;
      }
      const data = await res.json();
      setMessages((prev) => [
        ...prev,
        {
          id: `a-${Date.now()}`,
          role: "assistant",
          text: data.answer ?? data.draft ?? "No answer returned.",
          citations: Array.isArray(data.citations) ? data.citations : [],
        },
      ]);
    } catch {
      setMessages((prev) => [
        ...prev,
        {
          id: `e-${Date.now()}`,
          role: "assistant",
          text: "Could not reach the assistant service. Manual casework remains available.",
          isError: true,
        },
      ]);
    } finally {
      setBusy(false);
    }
  }

  function handleSubmit(event: FormEvent) {
    event.preventDefault();
    void askQuestion(input);
  }

  return (
    <aside
      aria-label="Contextual Case Assistant"
      className="w-full lg:w-96 lg:shrink-0 border-t lg:border-t-0 lg:border-l border-[#DCE2EA] bg-white flex flex-col max-h-[85vh] lg:max-h-[calc(100vh-57px)] lg:sticky lg:top-[57px]"
    >
      <div className="border-b border-[#DCE2EA] px-4 py-3 flex items-center justify-between gap-2">
        <div className="min-w-0">
          <p className="text-[11px] font-semibold uppercase tracking-wider text-[#1648D8]">Case Assistant</p>
          <p className="text-xs font-medium text-[#526174] truncate">Scope: {scopeLabel}</p>
        </div>
        <button
          type="button"
          onClick={onClose}
          className="rounded border border-[#DCE2EA] px-2 py-1 text-xs text-[#526174] hover:text-[#172334]"
        >
          Close
        </button>
      </div>

      <div className="border-b border-[#DCE2EA] bg-[#F8FAFC] px-3 py-2 flex flex-wrap gap-1.5">
        {QUICK_PROMPTS.map((qp) => (
          <button
            key={qp.label}
            type="button"
            disabled={busy}
            onClick={() => void askQuestion(qp.prompt)}
            className="rounded border border-[#DCE2EA] bg-white px-2 py-1 text-[11px] font-medium text-[#172334] hover:border-[#1648D8] hover:text-[#1648D8]"
          >
            {qp.label}
          </button>
        ))}
      </div>

      <div className="flex-1 overflow-y-auto p-4 space-y-3">
        {messages.map((msg) => (
          <div
            key={msg.id}
            className={`rounded-lg p-3 text-xs leading-relaxed ${
              msg.role === "user"
                ? "bg-[#172334] text-white ml-6"
                : msg.isError
                  ? "border border-amber-200 bg-amber-50 text-amber-900 mr-4"
                  : "border border-[#DCE2EA] bg-[#F8FAFC] text-[#172334] mr-4"
            }`}
          >
            <p className="whitespace-pre-wrap">{msg.text}</p>
            {msg.citations && msg.citations.length > 0 && (
              <div className="mt-2 border-t border-[#DCE2EA] pt-2 space-y-1">
                <p className="text-[10px] font-semibold uppercase tracking-wider text-[#526174]">Sources</p>
                {msg.citations.map((cit, idx) => (
                  <div key={idx} className="text-[11px] text-[#526174]">
                    <Link
                      href={enquiryId ? `${root}/enquiries/${encodeURIComponent(enquiryId)}?tab=documents` : `${root}/knowledge`}
                      className="font-medium text-[#1648D8] underline"
                    >
                      {cit.title || `${cit.source_type ?? "source"} ${cit.source_id ?? ""}`}
                    </Link>
                    {cit.version ? ` · v${cit.version}` : ""}
                  </div>
                ))}
              </div>
            )}
          </div>
        ))}
        {busy && <p role="status" className="text-xs text-[#526174]">Thinking…</p>}
      </div>

      <form onSubmit={handleSubmit} className="border-t border-[#DCE2EA] p-3 flex gap-2">
        <input
          type="text"
          aria-label="Ask the case assistant"
          placeholder="Ask about this case or firm guidance…"
          value={input}
          onChange={(e) => setInput(e.target.value)}
          disabled={busy}
          className="flex-1 rounded border border-[#DCE2EA] px-2.5 py-1.5 text-xs min-h-0"
        />
        <Button variant="primary" type="submit" disabled={busy || !input.trim()}>
          Ask
        </Button>
      </form>
    </aside>
  );
}
