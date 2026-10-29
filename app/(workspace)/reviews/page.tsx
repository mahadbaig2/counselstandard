"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { useStaff } from "@/app/components/staff-gate";
import { request, dateTime, type ReviewItem } from "@/app/lib/crm";
import { StatusBadge } from "@/app/components/ui/status-badge";
import { Icon } from "@/app/components/ui";

export default function ReviewsQueuePage() {
  const { user } = useStaff();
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
    } catch (err: any) {
      console.error("Failed to load reviews:", err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchReviews();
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
      setFeedback(`Review action completed: ${action.replace("_", " ")}`);
      setReviewNote("");
      await fetchReviews();
    } catch (err: any) {
      setFeedback(`Action failed: ${err.message}`);
    } finally {
      setActionInProgress(false);
    }
  };

  const filtered = reviews.filter((r) => {
    if (filterType === "all") return true;
    return r.type === filterType;
  });

  return (
    <div className="flex flex-col h-[calc(100vh-52px)] bg-slate-50 overflow-hidden">
      {/* Header bar */}
      <div className="px-6 py-4 bg-white border-b flex items-center justify-between flex-shrink-0" style={{ borderColor: "var(--color-border)" }}>
        <div>
          <h1 className="text-lg font-semibold text-slate-900">Review & Handoff Queue</h1>
          <p className="text-xs text-slate-500 mt-0.5">
            Operational items requiring human judgement, verification, or customer communication sign-off.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <span className="text-xs px-2.5 py-1 rounded bg-amber-50 text-amber-800 font-medium border border-amber-200">
            {reviews.length} pending items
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
        {/* Left list pane (45%) */}
        <div className="w-[45%] border-r bg-white flex flex-col overflow-hidden" style={{ borderColor: "var(--color-border)" }}>
          {/* Filter tabs */}
          <div className="px-4 py-2 border-b bg-slate-50 flex items-center gap-1 overflow-x-auto text-xs" style={{ borderColor: "var(--color-border)" }}>
            {[
              { id: "all", label: "All Reviews" },
              { id: "communication_approval", label: "Comms" },
              { id: "document_problem", label: "Documents" },
              { id: "integration_recovery", label: "Integrations" },
            ].map((tab) => (
              <button
                key={tab.id}
                onClick={() => setFilterType(tab.id)}
                className={`px-2.5 py-1 rounded font-medium transition-colors whitespace-nowrap ${
                  filterType === tab.id
                    ? "bg-blue-600 text-white"
                    : "text-slate-600 hover:bg-slate-200/60"
                }`}
              >
                {tab.label}
              </button>
            ))}
          </div>

          {/* List items */}
          <div className="flex-1 overflow-y-auto divide-y" style={{ borderColor: "var(--color-border)" }}>
            {loading ? (
              <div className="p-8 text-center text-xs text-slate-500">Loading review items...</div>
            ) : filtered.length === 0 ? (
              <div className="p-8 text-center text-xs text-slate-500">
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
                        ? "bg-blue-50/70 border-l-4 border-l-blue-600"
                        : "hover:bg-slate-50 border-l-4 border-l-transparent"
                    }`}
                  >
                    <div className="flex items-center justify-between mb-1">
                      <span className="text-[11px] font-semibold uppercase tracking-wider text-slate-500">
                        {r.type_label}
                      </span>
                      <span className="text-[11px] text-slate-400">{dateTime(r.created_at)}</span>
                    </div>
                    <h3 className="text-xs font-semibold text-slate-900 mb-1">{r.target_name}</h3>
                    <p className="text-xs text-slate-600 line-clamp-2 mb-2">{r.reason}</p>
                    <div className="flex items-center justify-between text-[11px] text-slate-400">
                      <span className="font-medium text-slate-600">Ref: {r.reference}</span>
                      <span>Owner: {r.owner_name}</span>
                    </div>
                  </div>
                );
              })
            )}
          </div>
        </div>

        {/* Right detail & action pane (55%) */}
        <div className="w-[55%] flex flex-col bg-slate-50 overflow-hidden">
          {selectedReview ? (
            <div className="flex-1 flex flex-col overflow-hidden">
              {/* Item header */}
              <div className="p-6 bg-white border-b flex-shrink-0" style={{ borderColor: "var(--color-border)" }}>
                <div className="flex items-center justify-between mb-2">
                  <span className="text-xs px-2 py-0.5 rounded bg-blue-50 text-blue-700 font-medium">
                    {selectedReview.type_label}
                  </span>
                  {selectedReview.enquiry_id && (
                    <Link
                      href={`/enquiries/${selectedReview.enquiry_id}`}
                      className="text-xs font-medium text-blue-600 hover:underline flex items-center gap-1"
                    >
                      View Canonical Enquiry &rarr;
                    </Link>
                  )}
                </div>
                <h2 className="text-base font-semibold text-slate-900">{selectedReview.target_name}</h2>
                <div className="text-xs text-slate-500 mt-1 flex items-center gap-3">
                  <span>Enquiry: <strong>{selectedReview.reference}</strong></span>
                  <span>&bull;</span>
                  <span>Owner: <strong>{selectedReview.owner_name}</strong></span>
                </div>
              </div>

              {/* Evidence & context body */}
              <div className="flex-1 overflow-y-auto p-6 space-y-4">
                <div className="p-4 bg-white rounded border" style={{ borderColor: "var(--color-border)" }}>
                  <h4 className="text-xs font-semibold text-slate-700 uppercase tracking-wider mb-2">
                    Review Trigger & Reason
                  </h4>
                  <p className="text-xs text-slate-800 leading-relaxed">{selectedReview.reason}</p>
                </div>

                {selectedReview.draft_body && (
                  <div className="p-4 bg-white rounded border" style={{ borderColor: "var(--color-border)" }}>
                    <div className="flex items-center justify-between mb-2">
                      <h4 className="text-xs font-semibold text-slate-700 uppercase tracking-wider">
                        Proposed WhatsApp Customer Message
                      </h4>
                      <span className="text-[11px] text-amber-700 font-medium">Partner Approval Required</span>
                    </div>
                    <div className="p-3 bg-slate-50 rounded border text-xs text-slate-800 whitespace-pre-wrap font-sans leading-relaxed" style={{ borderColor: "var(--color-border)" }}>
                      {selectedReview.draft_body}
                    </div>
                    <p className="text-[11px] text-slate-400 mt-2">
                      Approving will queue this message for transmission to the client's verified WhatsApp number within the 24-hour reply window.
                    </p>
                  </div>
                )}

                {selectedReview.document_id && selectedReview.enquiry_id && (
                  <div className="p-4 bg-white rounded border" style={{ borderColor: "var(--color-border)" }}>
                    <h4 className="text-xs font-semibold text-slate-700 uppercase tracking-wider mb-2">
                      Document Processing Evidence
                    </h4>
                    <p className="text-xs text-slate-600 mb-3">
                      This uploaded file produced an extraction fault or non-germane classification. You can inspect the binary file in the document viewer.
                    </p>
                    <Link
                      href={`/enquiries/${selectedReview.enquiry_id}/documents/${selectedReview.document_id}`}
                      className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded border bg-slate-50 hover:bg-slate-100 text-xs font-medium text-slate-700"
                      style={{ borderColor: "var(--color-border)" }}
                    >
                      <Icon name="attachment" className="w-3.5 h-3.5 text-blue-600" />
                      Open Full Document Review Screen
                    </Link>
                  </div>
                )}
              </div>

              {/* Action bar */}
              <div className="p-4 bg-white border-t flex-shrink-0 space-y-3" style={{ borderColor: "var(--color-border)" }}>
                <div>
                  <label className="block text-xs font-medium text-slate-700 mb-1">
                    Reviewer Decision Note (recorded in immutable audit log)
                  </label>
                  <input
                    type="text"
                    value={reviewNote}
                    onChange={(e) => setReviewNote(e.target.value)}
                    placeholder="Enter decision rationale..."
                    className="w-full text-xs px-3 py-2 rounded border bg-slate-50 focus:bg-white focus:outline-none focus:ring-1 focus:ring-blue-600"
                    style={{ borderColor: "var(--color-border)" }}
                  />
                </div>

                <div className="flex items-center justify-end gap-2">
                  {selectedReview.permitted_actions?.includes("reject") && (
                    <button
                      onClick={() => handleAction("reject")}
                      disabled={actionInProgress}
                      className="px-3.5 py-1.5 text-xs font-medium rounded border border-red-200 text-red-600 hover:bg-red-50 disabled:opacity-50"
                    >
                      Reject Draft
                    </button>
                  )}
                  {selectedReview.permitted_actions?.includes("approve_and_send") && (
                    <button
                      onClick={() => handleAction("approve_and_send")}
                      disabled={actionInProgress}
                      className="px-4 py-1.5 text-xs font-medium rounded bg-blue-600 hover:bg-blue-700 text-white disabled:opacity-50"
                    >
                      Approve and Send
                    </button>
                  )}
                  {selectedReview.permitted_actions?.includes("retry_filing") && (
                    <button
                      onClick={() => handleAction("retry_filing")}
                      disabled={actionInProgress}
                      className="px-4 py-1.5 text-xs font-medium rounded bg-blue-600 hover:bg-blue-700 text-white disabled:opacity-50"
                    >
                      Retry Filing Operation
                    </button>
                  )}
                  {selectedReview.permitted_actions?.includes("mark_reviewed") && (
                    <button
                      onClick={() => handleAction("mark_reviewed")}
                      disabled={actionInProgress}
                      className="px-4 py-1.5 text-xs font-medium rounded bg-blue-600 hover:bg-blue-700 text-white disabled:opacity-50"
                    >
                      Mark Reviewed
                    </button>
                  )}
                </div>
              </div>
            </div>
          ) : (
            <div className="flex-1 flex items-center justify-center text-xs text-slate-400">
              Select an item from the queue to view evidence and take review action.
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
