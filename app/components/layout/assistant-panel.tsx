"use client";

import { useState, useEffect, useRef } from "react";
import Link from "next/link";
import { usePathname, useParams } from "next/navigation";
import { request, Enquiry } from "../../lib/crm";

export interface AssistantItem {
  title: string;
  reference?: string;
  href?: string;
  subtitle?: string;
}

export interface ChatMessage {
  id: string;
  role: "user" | "assistant";
  text: string;
  items?: AssistantItem[];
  suggestions?: string[];
  attachedFile?: string;
  isError?: boolean;
  retryPrompt?: string;
}

interface AssistantApiResponse {
  reply: string;
  items?: AssistantItem[];
  suggestions?: string[];
}

function getInitialMessages(overdueCount = 3, reviewCount = 3): ChatMessage[] {
  return [
    {
      id: "msg-init-user",
      role: "user",
      text: "What needs my attention today?",
    },
    {
      id: "msg-init-assistant",
      role: "assistant",
      text: `You have **${overdueCount}** follow-ups due or overdue and **${reviewCount}** items awaiting review.`,
      items: [
        {
          title: "Review Elena's document",
          reference: "DEMO-ENQ-0004",
          href: "/enquiries/enq-demo-0004",
        },
        {
          title: "Assign Julian's enquiry",
          reference: "DEMO-ENQ-0009",
          href: "/enquiries/enq-demo-0009",
        },
        {
          title: "Check the SharePoint upload",
          reference: "DEMO-ENQ-0014",
          href: "/enquiries/enq-demo-0014",
        },
      ],
      suggestions: ["Summarise review queue", "Show overdue enquiries"],
    },
  ];
}

function formatRichText(text: string) {
  const parts = text.split(/(\*\*.*?\*\*)/g);
  return parts.map((part, idx) => {
    if (part.startsWith("**") && part.endsWith("**")) {
      return (
        <strong key={idx} className="font-semibold text-[#172334]">
          {part.slice(2, -2)}
        </strong>
      );
    }
    return <span key={idx}>{part}</span>;
  });
}

export function AssistantPanel({
  open,
  onToggle,
}: {
  open: boolean;
  onToggle: () => void;
}) {
  const pathname = usePathname();
  const params = useParams();
  const enquiryId =
    typeof params?.id === "string" && pathname?.startsWith("/enquiries/")
      ? params.id
      : undefined;
  const documentId =
    typeof params?.documentId === "string" ? params.documentId : undefined;

  const [liveCounts, setLiveCounts] = useState({ overdue: 3, reviews: 3 });
  const [messages, setMessages] = useState<ChatMessage[]>(() =>
    getInitialMessages(3, 3)
  );
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(false);
  const [attachedFile, setAttachedFile] = useState<string | null>(null);
  const [activeEnquiry, setActiveEnquiry] = useState<Enquiry | null>(null);

  const fileInputRef = useRef<HTMLInputElement>(null);
  const messagesEndRef = useRef<HTMLDivElement>(null);

  // Sync live counts on initial mount
  useEffect(() => {
    let mounted = true;
    Promise.all([
      request<{ counts: { overdue: number } }>(
        "/metrics/intake?is_test=true"
      ).catch(() => null),
      request<unknown[]>("/reviews").catch(() => null),
    ]).then(([metricsData, reviewsData]) => {
      if (!mounted) return;
      const overdue = metricsData?.counts?.overdue ?? 3;
      const revCount = Array.isArray(reviewsData) ? reviewsData.length : 3;
      setLiveCounts({ overdue, reviews: revCount });
      setMessages((prev) => {
        if (prev.length === 2 && prev[0].id === "msg-init-user") {
          return getInitialMessages(overdue, revCount);
        }
        return prev;
      });
    });
    return () => {
      mounted = false;
    };
  }, []);

  // Load contextual enquiry info when navigating to /enquiries/[id]
  useEffect(() => {
    let mounted = true;
    if (enquiryId && enquiryId !== "new" && enquiryId !== "contacts") {
      request<Enquiry>(`/enquiries/${enquiryId}`)
        .then((enq) => {
          if (mounted) setActiveEnquiry(enq);
        })
        .catch(() => {
          if (mounted) setActiveEnquiry(null);
        });
    } else {
      setActiveEnquiry(null);
    }
    return () => {
      mounted = false;
    };
  }, [enquiryId]);

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, loading]);

  // Compute human-readable context badge label
  function getContextLabel(): string {
    if (activeEnquiry) {
      return `${activeEnquiry.display_id} · ${activeEnquiry.contact_name}`;
    }
    if (pathname?.startsWith("/enquiries/new")) return "New enquiry intake";
    if (pathname?.startsWith("/enquiries/contacts"))
      return "Client contact record";
    if (pathname?.startsWith("/enquiries")) return "Enquiries register";
    if (pathname?.startsWith("/conversations")) return "WhatsApp conversations";
    if (pathname?.startsWith("/reviews")) return "Staff review queue";
    if (pathname?.startsWith("/knowledge")) return "Knowledge governance";
    if (pathname?.startsWith("/settings/team")) return "Team & access settings";
    if (pathname?.startsWith("/settings/assistants"))
      return "Assistant policy control";
    if (pathname?.startsWith("/settings/automation"))
      return "Workflow automation";
    if (pathname?.startsWith("/settings/integrations"))
      return "Connected integrations";
    if (pathname?.startsWith("/account")) return "Staff account";
    return "Workspace overview";
  }

  // Contextual quick prompts if user resets thread on a specific section
  function getContextualDefaultSuggestions(): string[] {
    if (activeEnquiry) {
      return [
        `Summarise ${activeEnquiry.display_id}`,
        `Draft follow-up for ${activeEnquiry.contact_name.split(" ")[0]}`,
      ];
    }
    if (pathname?.startsWith("/reviews")) {
      return ["Summarise review queue", "Review Elena's document"];
    }
    if (pathname?.startsWith("/enquiries")) {
      return ["Show overdue enquiries", "Show unassigned enquiries"];
    }
    if (pathname?.startsWith("/conversations")) {
      return ["Summarise WhatsApp threads", "What needs my attention today?"];
    }
    if (pathname?.startsWith("/knowledge")) {
      return [
        "Check approved knowledge sources",
        "What needs my attention today?",
      ];
    }
    return ["Summarise review queue", "Show overdue enquiries"];
  }

  async function sendPrompt(promptText: string) {
    const trimmed = promptText.trim();
    if ((!trimmed && !attachedFile) || loading) return;

    const currentFile = attachedFile;
    const userMessage: ChatMessage = {
      id: `user-${Date.now()}`,
      role: "user",
      text: trimmed || `Note file reference: ${currentFile}`,
      attachedFile: currentFile || undefined,
    };

    setMessages((prev) => [...prev, userMessage]);
    setInput("");
    setAttachedFile(null);
    setLoading(true);

    try {
      const res = await request<AssistantApiResponse>("/assistant/chat", {
        method: "POST",
        body: JSON.stringify({
          message: trimmed,
          pathname,
          enquiry_id: activeEnquiry?.id || enquiryId,
          document_id: documentId,
          attached_file_name: currentFile,
        }),
      });

      const assistantMessage: ChatMessage = {
        id: `assistant-${Date.now()}`,
        role: "assistant",
        text: res.reply,
        items: res.items || [],
        suggestions: res.suggestions?.length
          ? res.suggestions
          : getContextualDefaultSuggestions(),
      };
      setMessages((prev) => [...prev, assistantMessage]);
    } catch {
      const errorMessage: ChatMessage = {
        id: `assistant-err-${Date.now()}`,
        role: "assistant",
        text: "Unable to reach the assistant service right now. Please retry.",
        isError: true,
        retryPrompt: trimmed || "What needs my attention today?",
        suggestions: getContextualDefaultSuggestions(),
      };
      setMessages((prev) => [...prev, errorMessage]);
    } finally {
      setLoading(false);
    }
  }

  function handleResetConversation() {
    if (activeEnquiry) {
      setMessages([
        {
          id: `init-enq-${Date.now()}`,
          role: "assistant",
          text: `Focused on **${activeEnquiry.display_id}** (${activeEnquiry.contact_name}). Stage: **${activeEnquiry.stage.replaceAll("_", " ")}**. Ask about documents, next actions, or client outreach.`,
          items: [
            {
              title:
                activeEnquiry.next_action ||
                "Review enquiry timeline and next action",
              reference: activeEnquiry.display_id,
              href: `/enquiries/${activeEnquiry.id}`,
            },
          ],
          suggestions: [
            `Summarise ${activeEnquiry.display_id}`,
            `Draft follow-up for ${activeEnquiry.contact_name.split(" ")[0]}`,
          ],
        },
      ]);
    } else {
      setMessages(getInitialMessages(liveCounts.overdue, liveCounts.reviews));
    }
  }

  function handleFileChange(e: React.ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0];
    if (file) {
      setAttachedFile(file.name);
    }
    e.target.value = "";
  }

  const lastAssistantMessage = [...messages]
    .reverse()
    .find((m) => m.role === "assistant");
  const activeSuggestions =
    lastAssistantMessage?.suggestions || getContextualDefaultSuggestions();

  return (
    <aside
      style={{
        width: open ? "340px" : "44px",
        minWidth: open ? "340px" : "44px",
        transition:
          "width 300ms cubic-bezier(0.22, 1, 0.36, 1), min-width 300ms cubic-bezier(0.22, 1, 0.36, 1)",
      }}
      className="h-full bg-white border-l border-[#DCE2EA] shrink-0 relative overflow-hidden z-20"
    >
      {/* Collapsed Rail State */}
      <div
        style={{
          opacity: open ? 0 : 1,
          pointerEvents: open ? "none" : "auto",
          transform: open ? "translateX(-8px)" : "translateX(0)",
          transition: "opacity 200ms ease, transform 200ms ease",
        }}
        className="absolute inset-0 flex flex-col items-center py-3 select-none"
      >
        <button
          onClick={onToggle}
          title="Expand AI Assistant"
          aria-label="Expand AI Assistant"
          className="w-8 h-8 rounded-md bg-[#EDF3FF] !text-[#1648D8] hover:bg-[#1648D8] hover:!text-white flex items-center justify-center transition-colors shadow-2xs"
        >
          <svg className="w-4 h-4" viewBox="0 0 24 24" fill="currentColor">
            <path d="M9.813 15.904L9 18.75l-.813-2.846a4.5 4.5 0 00-3.09-3.09L2.25 12l2.846-.813a4.5 4.5 0 003.09-3.09L9 5.25l.813 2.846a4.5 4.5 0 003.09 3.09L15.75 12l-2.846.813a4.5 4.5 0 00-3.09 3.09zM18.259 8.715L18 9.75l-.259-1.035a3.375 3.375 0 00-2.455-2.456L14.25 6l1.036-.259a3.375 3.375 0 002.455-2.456L18 2.25l.259 1.035a3.375 3.375 0 002.456 2.456L21.75 6l-1.035.259a3.375 3.375 0 00-2.456 2.456z" />
          </svg>
        </button>
        <button
          onClick={onToggle}
          style={{ writingMode: "vertical-rl", transform: "rotate(180deg)" }}
          className="mt-4 text-[11px] font-semibold tracking-wider uppercase text-[#526174] hover:text-[#1648D8] transition-colors"
        >
          AI Assistant
        </button>
      </div>

      {/* Expanded Panel State */}
      <div
        style={{
          width: "340px",
          opacity: open ? 1 : 0,
          pointerEvents: open ? "auto" : "none",
          transform: open ? "translateX(0)" : "translateX(24px)",
          transition:
            "opacity 260ms cubic-bezier(0.22, 1, 0.36, 1), transform 300ms cubic-bezier(0.22, 1, 0.36, 1)",
        }}
        className="h-full flex flex-col"
      >
        {/* Top Header */}
        <div className="px-4 pt-3.5 pb-2.5 flex items-center justify-between shrink-0">
          <div className="flex items-center gap-2">
            <svg
              className="w-4 h-4 text-[#1648D8] shrink-0"
              viewBox="0 0 24 24"
              fill="none"
              stroke="currentColor"
              strokeWidth={2}
            >
              <path
                strokeLinecap="round"
                strokeLinejoin="round"
                d="M9.813 15.904L9 18.75l-.813-2.846a4.5 4.5 0 00-3.09-3.09L2.25 12l2.846-.813a4.5 4.5 0 003.09-3.09L9 5.25l.813 2.846a4.5 4.5 0 003.09 3.09L15.75 12l-2.846.813a4.5 4.5 0 00-3.09 3.09zM18.259 8.715L18 9.75l-.259-1.035a3.375 3.375 0 00-2.455-2.456L14.25 6l1.036-.259a3.375 3.375 0 002.455-2.456L18 2.25l.259 1.035a3.375 3.375 0 002.456 2.456L21.75 6l-1.035.259a3.375 3.375 0 00-2.456 2.456z"
              />
            </svg>
            <h2 className="text-[15px] font-bold text-[#172334] tracking-tight">
              AI Assistant
            </h2>
          </div>

          <div className="flex items-center gap-1">
            <button
              onClick={handleResetConversation}
              title="New conversation"
              aria-label="New conversation"
              className="w-6 h-6 rounded hover:bg-[#F1F5F9] !text-[#1648D8] flex items-center justify-center transition-colors"
            >
              <svg
                className="w-4 h-4"
                fill="none"
                viewBox="0 0 24 24"
                stroke="currentColor"
                strokeWidth={2}
              >
                <path
                  strokeLinecap="round"
                  strokeLinejoin="round"
                  d="M12 5v14M5 12h14"
                />
              </svg>
            </button>
            <button
              onClick={onToggle}
              title="Collapse AI Assistant"
              aria-label="Collapse AI Assistant"
              className="w-6 h-6 rounded hover:bg-[#F1F5F9] !text-[#1648D8] flex items-center justify-center transition-colors"
            >
              <svg
                className="w-4 h-4"
                fill="none"
                viewBox="0 0 24 24"
                stroke="currentColor"
                strokeWidth={2}
              >
                <path
                  strokeLinecap="round"
                  strokeLinejoin="round"
                  d="M5 12h14"
                />
              </svg>
            </button>
          </div>
        </div>

        {/* Context Indicator Pill */}
        <div className="px-4 pb-3 border-b border-[#F1F5F9] shrink-0">
          <div className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded bg-[#F1F5F9] border border-[#E2E8F0] text-[11px] font-medium text-[#526174]">
            <span className="w-2 h-2 rounded-full border border-[#526174] inline-block shrink-0" />
            <span className="truncate max-w-[260px]">{getContextLabel()}</span>
          </div>
        </div>

        {/* Scrollable Chat History */}
        <div
          style={{ scrollbarWidth: "none", msOverflowStyle: "none" }}
          className="flex-1 min-h-0 overflow-y-auto no-scrollbar px-4 py-4 space-y-3.5"
        >
          {messages.map((msg) => {
            if (msg.role === "user") {
              return (
                <div key={msg.id} className="flex flex-col items-end">
                  <div className="bg-[#EDF3FF] !text-[#1648D8] text-xs font-medium px-3.5 py-2 rounded-lg max-w-[88%] leading-relaxed shadow-2xs">
                    {msg.text}
                  </div>
                  {msg.attachedFile && (
                    <span className="text-[10px] text-[#526174] mt-1">
                      Attached: {msg.attachedFile}
                    </span>
                  )}
                </div>
              );
            }

            return (
              <div
                key={msg.id}
                className={`border rounded-lg p-3.5 text-xs space-y-3 leading-relaxed ${
                  msg.isError
                    ? "bg-red-50/70 border-red-200 text-[#B91C1C]"
                    : "bg-[#F5F7FA] border-[#E2E8F0]/80 text-[#172334]"
                }`}
              >
                <div className="whitespace-pre-line">
                  {formatRichText(msg.text)}
                </div>
                {msg.isError && msg.retryPrompt && (
                  <button
                    type="button"
                    onClick={() => sendPrompt(msg.retryPrompt!)}
                    className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded bg-white border border-red-300 text-[#B91C1C] hover:bg-red-50 text-[11px] font-semibold transition-colors"
                  >
                    Retry
                  </button>
                )}

                {msg.items && msg.items.length > 0 && (
                  <ol className="space-y-2.5 pt-0.5">
                    {msg.items.map((item, idx) => (
                      <li key={idx} className="flex items-start gap-1.5">
                        <span className="font-semibold text-[#172334] shrink-0">
                          {idx + 1}.
                        </span>
                        <div className="min-w-0 flex-1">
                          <div className="font-semibold text-[#172334] leading-snug">
                            {item.title}
                          </div>
                          {item.reference && item.href ? (
                            <Link
                              href={item.href}
                              className="inline-block text-[11px] font-medium !text-[#1648D8] hover:underline mt-0.5"
                            >
                              {item.reference}
                            </Link>
                          ) : item.reference ? (
                            <span className="inline-block text-[11px] font-medium text-[#1648D8] mt-0.5">
                              {item.reference}
                            </span>
                          ) : null}
                          {item.subtitle && (
                            <p className="text-[11px] text-[#526174] mt-0.5 leading-normal">
                              {item.subtitle}
                            </p>
                          )}
                        </div>
                      </li>
                    ))}
                  </ol>
                )}
              </div>
            );
          })}

          {loading && (
            <div className="bg-[#F5F7FA] border border-[#E2E8F0]/80 rounded-lg p-3 text-xs text-[#526174] flex items-center gap-2">
              <span className="w-2 h-2 rounded-full bg-[#1648D8] animate-pulse" />
              Checking workspace records…
            </div>
          )}

          {/* Quick Action Suggestion Chips */}
          {!loading && activeSuggestions.length > 0 && (
            <div className="flex flex-wrap gap-2 pt-1">
              {activeSuggestions.map((suggestion) => (
                <button
                  key={suggestion}
                  type="button"
                  onClick={() => sendPrompt(suggestion)}
                  className="px-2.5 py-1.5 rounded border border-[#1648D8]/40 bg-white !text-[#1648D8] hover:bg-[#EDF3FF] text-[11px] font-medium transition-colors shadow-2xs"
                >
                  {suggestion}
                </button>
              ))}
            </div>
          )}

          <div ref={messagesEndRef} />
        </div>

        {/* Bottom Composer */}
        <div className="p-3 border-t border-[#DCE2EA] bg-white shrink-0">
          {attachedFile && (
            <div className="mb-2 px-2.5 py-1 bg-[#EDF3FF] border border-[#1648D8]/20 rounded text-[11px] text-[#1648D8] flex items-center justify-between">
              <span className="truncate font-medium">{attachedFile}</span>
              <button
                type="button"
                onClick={() => setAttachedFile(null)}
                className="ml-2 text-[#526174] hover:text-[#172334]"
                aria-label="Remove attachment"
              >
                ×
              </button>
            </div>
          )}

          <form
            onSubmit={(e) => {
              e.preventDefault();
              sendPrompt(input);
            }}
            className="flex items-center gap-1.5 bg-[#F8FAFC] border border-[#DCE2EA] rounded-md px-2.5 py-1 focus-within:border-[#1648D8] focus-within:bg-white transition-colors"
          >
            <input
              type="text"
              value={input}
              onChange={(e) => setInput(e.target.value)}
              placeholder={
                activeEnquiry
                  ? `Ask about ${activeEnquiry.display_id}...`
                  : "Ask about your workspace..."
              }
              className="flex-1 !min-h-[30px] !p-0 !border-0 !bg-transparent !text-xs text-[#172334] placeholder-[#526174] focus:outline-none"
            />

            <input
              ref={fileInputRef}
              type="file"
              onChange={handleFileChange}
              className="hidden"
              accept=".pdf,.doc,.docx,.png,.jpg,.jpeg,.txt"
            />

            <button
              type="button"
              onClick={() => fileInputRef.current?.click()}
              title="Attach document for inspection"
              aria-label="Attach document"
              className="p-1 rounded hover:bg-[#E2E8F0]/60 !text-[#526174] hover:!text-[#172334] transition-colors shrink-0"
            >
              <svg
                className="w-4 h-4"
                fill="none"
                viewBox="0 0 24 24"
                stroke="currentColor"
                strokeWidth={1.8}
              >
                <path
                  strokeLinecap="round"
                  strokeLinejoin="round"
                  d="m21.44 11.05-9.19 9.19a6 6 0 0 1-8.49-8.49l9.19-9.19a4 4 0 0 1 5.66 5.66l-9.2 9.19a2 2 0 0 1-2.83-2.83l8.49-8.48"
                />
              </svg>
            </button>

            <button
              type="submit"
              disabled={loading || (!input.trim() && !attachedFile)}
              title="Send message"
              aria-label="Send message"
              className="w-7 h-7 rounded bg-[#1648D8] hover:bg-[#1039B2] disabled:opacity-50 !text-white flex items-center justify-center transition-colors shrink-0 shadow-2xs"
            >
              <svg
                className="w-3.5 h-3.5 text-white"
                viewBox="0 0 24 24"
                fill="currentColor"
              >
                <path d="M3.478 2.404a.75.75 0 0 0-.926.941l2.432 7.905H13.5a.75.75 0 0 1 0 1.5H4.984l-2.432 7.905a.75.75 0 0 0 .926.94 60.519 60.519 0 0 0 18.445-8.986.75.75 0 0 0 0-1.218A60.517 60.517 0 0 0 3.478 2.404Z" />
              </svg>
            </button>
          </form>
        </div>
      </div>
    </aside>
  );
}
