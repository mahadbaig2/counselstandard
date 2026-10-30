"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { request, dateTime, shortFileName, type ReviewItem } from "@/app/lib/crm";
import { Icon } from "@/app/components/ui";

export default function ReviewsQueuePage() {
  const [reviews, setReviews] = useState<ReviewItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [filterType, setFilterType] = useState<string>("all");
  const [selectedReview, setSelectedReview] = useState<ReviewItem | null>(null);
  const [actionInProgress, setActionInProgress] = useState(false);
  const [reviewNote, setReviewNote] = useState("");
  const [feedback, setFeedback] = useState<string | null>(null);

  const fetchReviews = async () => {
    try {
      setLoading(true);
      const data = await request<ReviewItem[]>("/reviews");
      setReviews(data);
      if (data.length > 0 && !selectedReview) {
        setSelectedReview(data[0]);
      }
    } catch (err: unknown) {
      console.error("Failed to load reviews:", err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void fetchReviews();
  }, []);

  const handleAction = async (action: string) => {
    if (!selectedReview) return;
    setActionInProgress(true);
    setFeedback(null);
    try {
      await request(`/reviews/${selectedReview.id}/action`, {
        method: "POST",
        body: JSON.stringify({ action, note: reviewNote }),
      });
      setFeedback(`Review updated: ${action.replace("_", " ")}`);
      setReviewNote("");
      await fetchReviews();
    } catch (err: unknown) {
      setFeedback(`Action failed: ${err instanceof Error ? err.message : "Request error"}`);
    } finally {
      setActionInProgress(false);
    }
  };

  const filtered = reviews.filter((r) => {
    if (filterType === "all") return true;
    return r.type === filterType;
  });

  return (
    <div className="flex flex-col h-[calc(100vh-52px)] bg-[#F5F7FA] overflow-hidden">
      {/* Header bar */}
      <div className="px-6 py-4 bg-white border-b border-[#DCE2EA] flex items-center justify-between flex-shrink-0">
        <div>
          <h1 className="text-lg font-semibold text-[#172334]">Review Queue</h1>
          <p className="text-xs text-[#526174] mt-0.5">
            Documents, approvals, and integration tasks awaiting staff attention.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <span className="text-xs px-2.5 py-1 rounded bg-amber-50 text-amber-800 font-medium border border-amber-200">
            {reviews.length} {reviews.length === 1 ? "queued item" : "queued items"}
          </span>
        </div>
      </div>

      {feedback && (
        <div className="px-6 py-2 bg-emerald-50 text-emerald-800 text-xs border-b border-emerald-200 flex-shrink-0">
          {feedback}
        </div>
      )}

      {/* Main split view */}
      <div className="flex-1 flex overflow-hidden">
        {/* Left list pane (42%) */}
        <div className="w-[42%] border-r border-[#DCE2EA] bg-white flex flex-col overflow-hidden">
          {/* Filter tabs */}
          <div className="px-4 py-2 border-b border-[#DCE2EA] bg-[#F8FAFC] flex items-center gap-1 overflow-x-auto text-xs">
            {[
              { id: "all", label: "All items" },
              { id: "document_problem", label: "Documents" },
              { id: "integration_recovery", label: "Integrations" },
              { id: "communication_approval", label: "Messages" },
            ].map((tab) => (
              <button
                key={tab.id}
                onClick={() => setFilterType(tab.id)}
                className={`px-2.5 py-1 rounded font-medium transition-colors whitespace-nowrap ${
                  filterType === tab.id
                    ? "bg-[#1648D8] text-white"
                    : "text-[#526174] hover:bg-slate-200/60"
                }`}
              >
                {tab.label}
              </button>
            ))}
          </div>

          {/* List items */}
          <div className="flex-1 overflow-y-auto divide-y divide-[#DCE2EA]">
            {loading ? (
              <div className="p-8 text-center text-xs text-[#526174]">Loading review items…</div>
            ) : filtered.length === 0 ? (
              <div className="p-8 text-center text-xs text-[#526174]">
                No items pending review in this category.
              </div>
            ) : (
              filtered.map((r) => {
                const isSelected = selectedReview?.id === r.id;
                return (
                  <div
                    key={r.id}
                    onClick={() => setSelectedReview(r)}
                    className={`p-4 cursor-pointer transition-colors ${
                      isSelected
                        ? "bg-[#EDF3FF]/70 border-l-4 border-l-[#1648D8]"
                        : "hover:bg-[#F8FAFC] border-l-4 border-l-transparent"
                    }`}
                  >
                    <div className="flex items-center justify-between mb-1">
                      <span className="text-[11px] font-semibold uppercase tracking-wider text-[#526174]">
                        {r.type_label}
                      </span>
                      <span className="text-[11px] text-[#526174]">{dateTime(r.created_at)}</span>
                    </div>
                    <h3 className="text-xs font-semibold text-[#172334] mb-1" title={r.target_name}>
                      {shortFileName(r.target_name)}
                    </h3>
                    <p className="text-xs text-[#526174] line-clamp-2 mb-2">{r.reason}</p>
                    <div className="flex items-center justify-between text-[11px] text-[#526174]">
                      <span className="font-semibold text-[#1648D8]">{r.reference}</span>
                      <span>Owner: {r.owner_name}</span>
                    </div>
                  </div>
                );
              })
            )}
          </div>
        </div>

        {/* Right detail & action pane (58%) */}
        <div className="w-[58%] flex flex-col bg-[#F5F7FA] overflow-hidden">
          {selectedReview ? (
            <div className="flex-1 flex flex-col overflow-hidden">
              {/* Item header */}
              <div className="p-6 bg-white border-b border-[#DCE2EA] flex-shrink-0">
                <div className="flex items-center justify-between mb-2">
                  <span className="text-xs px-2 py-0.5 rounded bg-[#EDF3FF] text-[#1648D8] font-medium">
                    {selectedReview.type_label}
                  </span>
                  {selectedReview.enquiry_id && (
                    <Link
                      href={`/enquiries/${selectedReview.enquiry_id}`}
                      className="text-xs font-semibold text-[#1648D8] hover:underline flex items-center gap-1"
                    >
                      Open enquiry →
                    </Link>
                  )}
                </div>
                <h2 className="text-base font-semibold text-[#172334]">{shortFileName(selectedReview.target_name)}</h2>
                <div className="text-xs text-[#526174] mt-1 flex items-center gap-2.5">
                  <span>Enquiry: <strong className="text-[#172334]">{selectedReview.reference}</strong></span>
                  <span>·</span>
                  <span>Owner: <strong className="text-[#172334]">{selectedReview.owner_name}</strong></span>
                </div>
              </div>

              {/* Evidence & context body */}
              <div className="flex-1 overflow-y-auto p-6 space-y-4">
                <div className="p-4 bg-white rounded border border-[#DCE2EA]">
                  <h4 className="text-xs font-semibold text-[#526174] uppercase tracking-wider mb-1.5">
                    Summary
                  </h4>
                  <p className="text-xs text-[#172334] font-medium leading-relaxed">{selectedReview.reason}</p>

                  {selectedReview.technical_details && (
                    <details className="mt-3 pt-2.5 border-t border-[#DCE2EA] text-[11px] text-[#526174]">
                      <summary className="cursor-pointer font-semibold hover:text-[#172334] select-none">
                        Technical details
                      </summary>
                      <div className="mt-1.5 p-2.5 rounded bg-[#F8FAFC] border border-[#DCE2EA] font-mono text-[10px] space-y-1">
                        <div>Diagnostic: {selectedReview.technical_details}</div>
                        <div>Target: {selectedReview.target_name}</div>
                      </div>
                    </details>
                  )}
                </div>

                {selectedReview.draft_body && (
                  <div className="p-4 bg-white rounded border border-[#DCE2EA]">
                    <div className="flex items-center justify-between mb-2">
                      <h4 className="text-xs font-semibold text-[#526174] uppercase tracking-wider">
                        Proposed client message
                      </h4>
                      <span className="text-[11px] text-amber-700 font-medium">Approval required</span>
                    </div>
                    <div className="p-3 bg-[#F8FAFC] rounded border border-[#DCE2EA] text-xs text-[#172334] whitespace-pre-wrap font-sans leading-relaxed">
                      {selectedReview.draft_body}
                    </div>
                  </div>
                )}

                {selectedReview.document_id && selectedReview.enquiry_id && (
                  <div className="p-4 bg-white rounded border border-[#DCE2EA]">
                    <h4 className="text-xs font-semibold text-[#526174] uppercase tracking-wider mb-1.5">
                      Uploaded document
                    </h4>
                    <p className="text-xs text-[#526174] mb-3">
                      Open the document viewer to inspect the uploaded file alongside its extracted text and preliminary reading.
                    </p>
                    <Link
                      href={`/enquiries/${selectedReview.enquiry_id}/documents/${selectedReview.document_id}`}
                      className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded border border-[#DCE2EA] bg-[#F8FAFC] hover:bg-slate-100 text-xs font-semibold text-[#1648D8]"
                    >
                      <Icon name="attachment" className="w-3.5 h-3.5 text-[#1648D8]" />
                      Review document
                    </Link>
                  </div>
                )}
              </div>

              {/* Action bar */}
              <div className="p-4 bg-white border-t border-[#DCE2EA] flex-shrink-0 space-y-3">
                <div>
                  <label className="block text-xs font-medium text-[#172334] mb-1">
                    Review note
                  </label>
                  <input
                    type="text"
                    value={reviewNote}
                    onChange={(e) => setReviewNote(e.target.value)}
                    placeholder="Add a note for the enquiry timeline…"
                    className="w-full text-xs px-3 py-2 rounded border border-[#CBD5E1] bg-white focus:outline-none focus:ring-1 focus:ring-[#1648D8]"
                  />
                </div>

                <div className="flex items-center justify-end gap-2">
                  {selectedReview.permitted_actions?.includes("reject") && (
                    <button
                      onClick={() => handleAction("reject")}
                      disabled={actionInProgress}
                      className="px-3.5 py-1.5 text-xs font-medium rounded border border-red-200 text-red-600 hover:bg-red-50 disabled:opacity-50"
                    >
                      Reject draft
                    </button>
                  )}
                  {selectedReview.permitted_actions?.includes("approve_and_send") && (
                    <button
                      onClick={() => handleAction("approve_and_send")}
                      disabled={actionInProgress}
                      className="px-4 py-1.5 text-xs font-medium rounded bg-[#1648D8] hover:bg-[#1039B2] text-white disabled:opacity-50"
                    >
                      Approve & send
                    </button>
                  )}
                  {selectedReview.permitted_actions?.includes("retry_filing") && (
                    <button
                      onClick={() => handleAction("retry_filing")}
                      disabled={actionInProgress}
                      className="px-4 py-1.5 text-xs font-medium rounded bg-[#1648D8] hover:bg-[#1039B2] text-white disabled:opacity-50"
                    >
                      Retry SharePoint upload
                    </button>
                  )}
                  {selectedReview.permitted_actions?.includes("mark_reviewed") && (
                    <button
                      onClick={() => handleAction("mark_reviewed")}
                      disabled={actionInProgress}
                      className="px-4 py-1.5 text-xs font-medium rounded bg-[#1648D8] hover:bg-[#1039B2] text-white disabled:opacity-50"
                    >
                      Mark reviewed
                    </button>
                  )}
                </div>
              </div>
            </div>
          ) : (
            <div className="flex-1 flex items-center justify-center text-xs text-[#526174]">
              Select an item from the queue to view details.
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
