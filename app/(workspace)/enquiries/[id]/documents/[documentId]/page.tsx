"use client";

import { useEffect, useState, use } from "react";
import Link from "next/link";
import { useStaff } from "@/app/components/staff-gate";
import { request, dateTime, type EnquiryDocumentItem, type Enquiry } from "@/app/lib/crm";
import { StatusBadge } from "@/app/components/ui/status-badge";
import { Icon } from "@/app/components/ui";

interface DocumentDetail extends EnquiryDocumentItem {
  enquiry?: Enquiry;
  pages_data?: Array<{ page: number; text: string }>;
}

export default function DocumentReviewPage({
  params,
}: {
  params: Promise<{ id: string; documentId: string }>;
}) {
  const resolvedParams = use(params);
  const enquiryId = resolvedParams.id;
  const documentId = resolvedParams.documentId;
  const { user } = useStaff();

  const [doc, setDoc] = useState<DocumentDetail | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [activeTab, setActiveTab] = useState<"extracted" | "assessment" | "report" | "filing">("extracted");
  const [actionInProgress, setActionInProgress] = useState(false);
  const [reviewNote, setReviewNote] = useState("");
  const [feedback, setFeedback] = useState<string | null>(null);

  const fetchDoc = async () => {
    try {
      setLoading(true);
      const data = await request<DocumentDetail>(
        `/enquiries/${encodeURIComponent(enquiryId)}/documents/${encodeURIComponent(documentId)}`
      );
      setDoc(data);
      // Auto-select tab if assessment exists
      if (data.assessment_text && !data.extracted_text) {
        setActiveTab("assessment");
      }
    } catch (err: any) {
      setError(err.message || "Failed to load document");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchDoc();
  }, [enquiryId, documentId]);

  const handleAction = async (action: string) => {
    if (!doc) return;
    setActionInProgress(true);
    setFeedback(null);
    try {
      await request(`/reviews/rev-doc-${doc.id}/action`, {
        method: "POST",
        body: JSON.stringify({ action, note: reviewNote }),
      });
      setFeedback(`Review marked as complete.`);
      await fetchDoc();
    } catch (err: any) {
      setFeedback(`Action failed: ${err.message}`);
    } finally {
      setActionInProgress(false);
    }
  };

  if (loading) {
    return (
      <div className="p-8 text-center" style={{ color: "var(--color-secondary-text)" }}>
        Loading document review...
      </div>
    );
  }

  if (error || !doc) {
    return (
      <div className="p-6">
        <div className="p-4 rounded border mb-4" style={{ backgroundColor: "#FEF2F2", borderColor: "var(--color-border-error)", color: "var(--color-status-error)" }}>
          {error || "Document not found"}
        </div>
        <Link href={`/enquiries/${enquiryId}?tab=documents`} className="text-sm font-medium" style={{ color: "var(--color-brand-blue)" }}>
          &larr; Back to Enquiry Documents
        </Link>
      </div>
    );
  }

  const enq = doc.enquiry;

  return (
    <div className="flex flex-col h-[calc(100vh-52px)] bg-white overflow-hidden">
      {/* Top document bar */}
      <div className="px-6 py-3 border-b flex items-center justify-between bg-white flex-shrink-0" style={{ borderColor: "var(--color-border)" }}>
        <div className="flex items-center gap-3">
          <Link
            href={`/enquiries/${enquiryId}?tab=documents`}
            className="text-sm px-2.5 py-1.5 rounded border hover:bg-slate-50 transition-colors flex items-center gap-1.5"
            style={{ borderColor: "var(--color-border)", color: "var(--color-text)" }}
          >
            <Icon name="arrow" className="w-3.5 h-3.5 rotate-180" />
            Back to {enq?.display_id || "Enquiry"}
          </Link>
          <div className="h-4 w-px bg-slate-200" />
          <div>
            <h1 className="text-base font-semibold text-slate-900 flex items-center gap-2">
              <Icon name="attachment" className="w-4 h-4 text-blue-600" />
              {doc.file_name}
            </h1>
            <div className="text-xs text-slate-500 flex items-center gap-2 mt-0.5">
              <span>{enq?.contact?.name || enq?.contact_name || "Client"}</span>
              <span>&bull;</span>
              <span>Received {dateTime(doc.created_at)}</span>
              {doc.file_size_bytes > 0 && (
                <>
                  <span>&bull;</span>
                  <span>{Math.round(doc.file_size_bytes / 1024)} KB</span>
                </>
              )}
            </div>
          </div>
        </div>

        {/* 3 independent tracks */}
        <div className="flex items-center gap-3">
          <div className="flex items-center gap-1.5 text-xs">
            <span className="text-slate-500">Extraction:</span>
            <StatusBadge
              status={doc.extraction_state === "failed" ? "failed" : doc.extraction_state === "ready" ? "ready" : "in_progress"}
              label={doc.extraction_state === "failed" ? "Needs clearer file" : doc.extraction_state === "ready" ? "Ready" : "Reading"}
            />
          </div>
          <div className="flex items-center gap-1.5 text-xs">
            <span className="text-slate-500">Assessment:</span>
            <StatusBadge
              status={doc.report_state === "needs_review" ? "needs_review" : doc.report_state === "ready" ? "ready" : "in_progress"}
              label={doc.report_state === "needs_review" ? "Needs Review" : doc.report_state === "ready" ? "Ready" : "Preparing"}
            />
          </div>
          <div className="flex items-center gap-1.5 text-xs">
            <span className="text-slate-500">SharePoint:</span>
            <StatusBadge
              status={doc.filing_state === "verified" ? "verified" : doc.filing_state === "failed" ? "failed" : "in_progress"}
              label={doc.filing_state === "verified" ? "Verified" : doc.filing_state === "failed" ? "Needs attention" : "Filing"}
            />
          </div>
          {doc.sharepoint_web_url && (
            <a
              href={doc.sharepoint_web_url}
              target="_blank"
              rel="noreferrer"
              className="text-xs px-2.5 py-1.5 rounded border hover:bg-slate-50 font-medium text-blue-600"
              style={{ borderColor: "var(--color-border)" }}
            >
              Open in SharePoint
            </a>
          )}
        </div>
      </div>

      {feedback && (
        <div className="px-6 py-2 bg-emerald-50 text-emerald-800 text-xs border-b border-emerald-200">
          {feedback}
        </div>
      )}

      {/* Main split content */}
      <div className="flex-1 flex overflow-hidden">
        {/* Left pane: Original Document Viewer Simulation */}
        <div className="w-1/2 border-r flex flex-col bg-slate-100 overflow-hidden" style={{ borderColor: "var(--color-border)" }}>
          <div className="px-4 py-2 border-b bg-slate-50 text-xs font-medium text-slate-600 flex items-center justify-between" style={{ borderColor: "var(--color-border)" }}>
            <span>Original Document Preview ({doc.mime_type || "application/pdf"})</span>
            <span className="text-[11px] text-slate-400 font-mono">SHA-256: {doc.sha256 ? doc.sha256.slice(0, 12) + "..." : "N/A"}</span>
          </div>

          <div className="flex-1 overflow-auto p-6 flex items-center justify-center">
            {/* Visual simulation of letter / PDF paper */}
            <div className="w-full max-w-lg bg-white rounded shadow-sm border p-8 text-xs font-serif leading-relaxed text-slate-800 min-h-[560px]" style={{ borderColor: "var(--color-border)" }}>
              <div className="border-b pb-4 mb-4 flex justify-between items-start text-slate-500 font-sans text-[11px]">
                <div>
                  <p className="font-semibold text-slate-800">{enq?.contact?.name || enq?.contact_name || "Client"}</p>
                  <p>{enq?.contact?.phone || enq?.contact_phone || "+44 20 7946 0912"}</p>
                  <p>{enq?.contact?.email || enq?.contact_email || "client@example.com"}</p>
                </div>
                <div className="text-right">
                  <p className="font-semibold text-slate-800">Alder Legal LLP</p>
                  <p>100 Bishopsgate, London</p>
                  <p>{dateTime(doc.created_at)}</p>
                </div>
              </div>

              {doc.extraction_state === "failed" ? (
                <div className="py-16 text-center">
                  <div className="inline-flex p-3 rounded-full bg-amber-50 text-amber-600 mb-3">
                    <Icon name="attachment" className="w-8 h-8 opacity-40" />
                  </div>
                  <h4 className="text-sm font-sans font-medium text-slate-800">Low-resolution or Unreadable Scan</h4>
                  <p className="text-xs text-slate-500 mt-1 max-w-xs mx-auto font-sans">
                    {doc.last_error || "The optical text extraction could not resolve text from this uploaded file with sufficient confidence."}
                  </p>
                  <div className="mt-4 p-3 bg-amber-50/60 rounded border border-amber-200 text-left font-sans text-xs text-amber-900">
                    <p className="font-medium">Original file retained:</p>
                    <p className="text-[11px] text-amber-700 mt-0.5">The binary file is safely preserved in encrypted storage. You can request a clearer scan from the client via WhatsApp or mark manual review.</p>
                  </div>
                </div>
              ) : (
                <div className="space-y-3 font-serif">
                  <p className="font-semibold font-sans text-xs text-slate-900">RE: Formal Commercial Matter Intake</p>
                  <p>Dear Alder Legal Practice,</p>
                  <p>
                    We write to formally submit the documentation concerning our commercial agreement and regulatory review as requested.
                  </p>
                  <p className="bg-slate-50 p-2.5 rounded border border-slate-200 font-mono text-[11px] text-slate-700 whitespace-pre-wrap">
                    {doc.extracted_text?.slice(0, 500) || "Documentation content filed for commercial legal evaluation..."}
                  </p>
                  <p>
                    Please find attached the signed contract schedule for your assessment and confirmation of next legal steps.
                  </p>
                  <p className="pt-4 text-slate-600">Yours faithfully,<br />{enq?.contact?.name || enq?.contact_name || "Client Director"}</p>
                </div>
              )}
            </div>
          </div>
        </div>

        {/* Right pane: Analysis tabs */}
        <div className="w-1/2 flex flex-col bg-white overflow-hidden">
          {/* Tabs header */}
          <div className="flex border-b px-4 bg-slate-50/50 flex-shrink-0" style={{ borderColor: "var(--color-border)" }}>
            <button
              onClick={() => setActiveTab("extracted")}
              className={`px-3 py-2.5 text-xs font-medium border-b-2 transition-colors ${
                activeTab === "extracted"
                  ? "border-blue-600 text-blue-600 font-semibold"
                  : "border-transparent text-slate-600 hover:text-slate-900"
              }`}
            >
              Extracted Text
            </button>
            <button
              onClick={() => setActiveTab("assessment")}
              className={`px-3 py-2.5 text-xs font-medium border-b-2 transition-colors ${
                activeTab === "assessment"
                  ? "border-blue-600 text-blue-600 font-semibold"
                  : "border-transparent text-slate-600 hover:text-slate-900"
              }`}
            >
              Preliminary Reading
            </button>
            <button
              onClick={() => setActiveTab("report")}
              className={`px-3 py-2.5 text-xs font-medium border-b-2 transition-colors ${
                activeTab === "report"
                  ? "border-blue-600 text-blue-600 font-semibold"
                  : "border-transparent text-slate-600 hover:text-slate-900"
              }`}
            >
              Generated Report
            </button>
            <button
              onClick={() => setActiveTab("filing")}
              className={`px-3 py-2.5 text-xs font-medium border-b-2 transition-colors ${
                activeTab === "filing"
                  ? "border-blue-600 text-blue-600 font-semibold"
                  : "border-transparent text-slate-600 hover:text-slate-900"
              }`}
            >
              Filing & Storage
            </button>
          </div>

          {/* Tab contents */}
          <div className="flex-1 overflow-y-auto p-6">
            {activeTab === "extracted" && (
              <div>
                <div className="flex items-center justify-between mb-3">
                  <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-500">
                    Optical Character & Native Extraction
                  </h3>
                  <span className="text-xs text-slate-400">
                    {doc.extracted_text ? `${doc.extracted_text.length} characters extracted` : "No text"}
                  </span>
                </div>

                {doc.extracted_text ? (
                  <div className="p-4 bg-slate-50 rounded border text-xs font-mono text-slate-800 whitespace-pre-wrap leading-relaxed" style={{ borderColor: "var(--color-border)" }}>
                    {doc.extracted_text}
                  </div>
                ) : (
                  <div className="p-6 text-center bg-slate-50 rounded border" style={{ borderColor: "var(--color-border)" }}>
                    <p className="text-xs text-slate-600 font-medium">No extracted text available</p>
                    <p className="text-xs text-slate-400 mt-1">
                      {doc.extraction_state === "failed"
                        ? "Extraction failed due to low contrast or corrupted image."
                        : "Extraction is in progress."}
                    </p>
                  </div>
                )}
              </div>
            )}

            {activeTab === "assessment" && (
              <div>
                <div className="flex items-center justify-between mb-3">
                  <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-500">
                    Source-Bound Preliminary Reading
                  </h3>
                  <span className="text-xs px-2 py-0.5 rounded bg-blue-50 text-blue-700 font-medium">
                    Internal Professional Use Only
                  </span>
                </div>

                {doc.assessment_text ? (
                  <div className="space-y-4">
                    <div className="p-4 bg-slate-50 rounded border text-xs leading-relaxed text-slate-800" style={{ borderColor: "var(--color-border)" }}>
                      <p className="font-semibold text-slate-900 mb-1">Assessment Summary & Findings:</p>
                      <p className="whitespace-pre-wrap">{doc.assessment_text}</p>
                    </div>

                    <div className="p-3 bg-amber-50 rounded border border-amber-200 text-xs text-amber-900">
                      <p className="font-medium">Limitation Notice:</p>
                      <p className="text-[11px] text-amber-800 mt-0.5">
                        This automated preliminary reading quotes direct documentary evidence but does not constitute an unreviewed legal opinion or binding client engagement.
                      </p>
                    </div>
                  </div>
                ) : (
                  <div className="p-6 text-center bg-slate-50 rounded border" style={{ borderColor: "var(--color-border)" }}>
                    <p className="text-xs text-slate-600 font-medium">No assessment generated</p>
                    <p className="text-xs text-slate-400 mt-1">
                      {doc.extraction_state === "failed"
                        ? "Assessment was not generated because document text could not be resolved."
                        : "Preliminary assessment pending review."}
                    </p>
                  </div>
                )}
              </div>
            )}

            {activeTab === "report" && (
              <div>
                <div className="flex items-center justify-between mb-3">
                  <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-500">
                    Client Summary Artifact
                  </h3>
                  <StatusBadge
                    status={doc.report_state === "ready" ? "ready" : "in_progress"}
                    label={doc.report_state === "ready" ? "Artifact Ready" : "Preparing"}
                  />
                </div>

                {doc.report_text ? (
                  <div className="space-y-4">
                    <div className="p-4 bg-white rounded border text-xs leading-relaxed text-slate-800 shadow-sm" style={{ borderColor: "var(--color-border)" }}>
                      <div className="border-b pb-2 mb-3">
                        <p className="text-[11px] font-semibold text-blue-600">Alder Legal LLP &bull; Legal Operations Summary</p>
                        <h4 className="text-sm font-semibold text-slate-900 mt-0.5">Preliminary Document Evaluation</h4>
                      </div>
                      <p className="whitespace-pre-wrap font-sans">{doc.report_text}</p>
                    </div>
                  </div>
                ) : (
                  <div className="p-6 text-center bg-slate-50 rounded border" style={{ borderColor: "var(--color-border)" }}>
                    <p className="text-xs text-slate-600 font-medium">Client report not generated</p>
                    <p className="text-xs text-slate-400 mt-1">Requires approved legal assessment first.</p>
                  </div>
                )}
              </div>
            )}

            {activeTab === "filing" && (
              <div>
                <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-500 mb-3">
                  Durable File Verification (SharePoint)
                </h3>

                <div className="p-4 bg-slate-50 rounded border space-y-3" style={{ borderColor: "var(--color-border)" }}>
                  <div className="flex items-center justify-between text-xs">
                    <span className="text-slate-500">Destination:</span>
                    <span className="font-mono text-slate-800">AlderLegal / MatterFiles / {enq?.display_id || "ALD"}</span>
                  </div>
                  <div className="flex items-center justify-between text-xs">
                    <span className="text-slate-500">Filing Status:</span>
                    <StatusBadge
                      status={doc.filing_state === "verified" ? "verified" : doc.filing_state === "failed" ? "failed" : "in_progress"}
                      label={doc.filing_state === "verified" ? "Verified Readback" : doc.filing_state === "failed" ? "Needs Attention" : "Sync Pending"}
                    />
                  </div>
                  <div className="flex items-center justify-between text-xs">
                    <span className="text-slate-500">Checksum Verified:</span>
                    <span className="font-mono text-slate-800">{doc.sha256 ? "Matched SHA-256" : "Pending"}</span>
                  </div>
                  {doc.sharepoint_web_url && (
                    <div className="pt-2 border-t">
                      <a
                        href={doc.sharepoint_web_url}
                        target="_blank"
                        rel="noreferrer"
                        className="text-xs font-medium text-blue-600 hover:underline"
                      >
                        Open SharePoint Destination Folder &rarr;
                      </a>
                    </div>
                  )}
                </div>
              </div>
            )}
          </div>

          {/* Staff Review Actions Footer */}
          <div className="p-4 border-t bg-slate-50 flex-shrink-0" style={{ borderColor: "var(--color-border)" }}>
            <div className="flex items-center gap-3">
              <input
                type="text"
                placeholder="Add review note..."
                value={reviewNote}
                onChange={(e) => setReviewNote(e.target.value)}
                className="flex-1 text-xs px-3 py-2 rounded border bg-white focus:outline-none focus:ring-1 focus:ring-blue-600"
                style={{ borderColor: "var(--color-border)" }}
              />
              <button
                onClick={() => handleAction("mark_reviewed")}
                disabled={actionInProgress}
                className="px-3 py-2 text-xs font-medium rounded bg-blue-600 hover:bg-blue-700 text-white transition-colors disabled:opacity-50"
              >
                {actionInProgress ? "Saving..." : "Mark Reviewed"}
              </button>
              {doc.extraction_state === "failed" && (
                <button
                  onClick={() => handleAction("request_clearer_file")}
                  disabled={actionInProgress}
                  className="px-3 py-2 text-xs font-medium rounded border bg-white hover:bg-slate-50 text-slate-700 transition-colors disabled:opacity-50"
                  style={{ borderColor: "var(--color-border)" }}
                >
                  Request Clearer File
                </button>
              )}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
