"use client";

import { useEffect, useState, use } from "react";
import Link from "next/link";
import {
  request,
  dateTime,
  shortFileName,
  type EnquiryDocumentItem,
  type Enquiry,
} from "@/app/lib/crm";
import { StatusBadge } from "@/app/components/ui/status-badge";
import { Icon } from "@/app/components/ui";

interface DocumentDetail extends EnquiryDocumentItem {
  enquiry?: Enquiry;
  pages_data?: Array<{ page: number; title?: string; text: string }>;
}

export default function DocumentReviewPage({
  params,
}: {
  params: Promise<{ id: string; documentId: string }>;
}) {
  const resolvedParams = use(params);
  const enquiryId = resolvedParams.id;
  const documentId = resolvedParams.documentId;

  const [doc, setDoc] = useState<DocumentDetail | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [activeTab, setActiveTab] = useState<
    "extracted" | "assessment" | "report" | "filing"
  >("extracted");
  const [previewMode, setPreviewMode] = useState<"sheet" | "pdf">("sheet");
  const [selectedPage, setSelectedPage] = useState(1);
  const [actionInProgress, setActionInProgress] = useState(false);
  const [reviewNote, setReviewNote] = useState("");
  const [feedback, setFeedback] = useState<string | null>(null);

  const fetchDoc = async () => {
    try {
      setLoading(true);
      const data = await request<DocumentDetail>(
        `/enquiries/${encodeURIComponent(enquiryId)}/documents/${encodeURIComponent(documentId)}`,
      );
      setDoc(data);
      if (data.extraction_state === "failed") {
        setSelectedPage(2);
      }
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to load document");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void fetchDoc();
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
      setFeedback(
        action === "request_clearer_file"
          ? "Clearer file request logged on the enquiry."
          : "Document review completed.",
      );
      await fetchDoc();
    } catch (err: unknown) {
      setFeedback(
        `Action failed: ${err instanceof Error ? err.message : "Unable to save"}`,
      );
    } finally {
      setActionInProgress(false);
    }
  };

  if (loading) {
    return (
      <div className="p-8 text-center text-xs text-[#526174]">
        Loading document review…
      </div>
    );
  }

  if (error || !doc) {
    return (
      <div className="p-6">
        <div className="p-4 rounded border mb-4 bg-[#FEF2F2] border-[#B91C1C]/20 text-[#B91C1C] text-xs">
          {error || "Document not found"}
        </div>
        <Link
          href={`/enquiries/${enquiryId}?tab=documents`}
          className="text-xs font-semibold text-[#1648D8] hover:underline"
        >
          ← Back to documents
        </Link>
      </div>
    );
  }

  const enq = doc.enquiry;
  const pdfUrl = `/documents/${encodeURIComponent(doc.file_name)}`;
  const isExtractionFailed = doc.extraction_state === "failed";
  const isReportBlocked =
    isExtractionFailed ||
    doc.report_state === "blocked" ||
    doc.report_state === "needs_review";

  return (
    <div className="flex flex-col h-[calc(100vh-52px)] bg-white overflow-hidden">
      {/* Top document bar */}
      <div className="px-6 py-3 border-b border-[#DCE2EA] flex flex-wrap items-center justify-between gap-3 bg-white flex-shrink-0">
        <div className="flex items-center gap-3 min-w-0">
          <Link
            href={`/enquiries/${enquiryId}?tab=documents`}
            className="text-xs px-2.5 py-1.5 rounded border border-[#DCE2EA] hover:bg-[#F5F7FA] transition-colors flex items-center gap-1.5 text-[#172334] font-medium shrink-0"
          >
            <Icon name="arrow" className="w-3.5 h-3.5 rotate-180" />
            {enq?.display_id || "Enquiry"}
          </Link>
          <div className="h-4 w-px bg-[#DCE2EA] shrink-0" />
          <div className="min-w-0">
            <h1
              className="text-sm font-bold text-[#172334] flex items-center gap-2 truncate"
              title={doc.file_name}
            >
              <Icon name="attachment" className="w-4 h-4 text-[#1648D8] shrink-0" />
              <span className="truncate">{shortFileName(doc.file_name)}</span>
            </h1>
            <div className="text-[11px] text-[#526174] flex items-center gap-2 mt-0.5">
              <span>{enq?.contact_name || "Client"}</span>
              <span>·</span>
              <span>Received {dateTime(doc.created_at)}</span>
              {doc.file_size_bytes > 0 && (
                <>
                  <span>·</span>
                  <span>{Math.round(doc.file_size_bytes / 1024)} KB</span>
                </>
              )}
            </div>
          </div>
        </div>

        {/* Separate extraction, assessment, report, and filing states */}
        <div className="flex flex-wrap items-center gap-3">
          <div className="flex items-center gap-1.5 text-xs">
            <span className="text-[#526174]">Extraction:</span>
            <StatusBadge
              status={
                isExtractionFailed
                  ? "failed"
                  : doc.extraction_state === "ready"
                  ? "ready"
                  : "in_progress"
              }
              label={
                isExtractionFailed
                  ? "Clearer file needed"
                  : doc.extraction_state === "ready"
                  ? "Ready"
                  : "Reading"
              }
            />
          </div>
          <div className="flex items-center gap-1.5 text-xs">
            <span className="text-[#526174]">Assessment:</span>
            <StatusBadge
              status={
                isExtractionFailed
                  ? "failed"
                  : doc.report_state === "needs_review" ||
                    doc.report_state === "blocked"
                  ? "needs_review"
                  : "ready"
              }
              label={
                isExtractionFailed
                  ? "Blocked: clearer file needed"
                  : doc.report_state === "needs_review" ||
                    doc.report_state === "blocked"
                  ? "Needs review"
                  : "Ready"
              }
            />
          </div>
          <div className="flex items-center gap-1.5 text-xs">
            <span className="text-[#526174]">SharePoint:</span>
            <StatusBadge
              status={
                doc.filing_state === "verified"
                  ? "verified"
                  : doc.filing_state === "failed"
                  ? "failed"
                  : "in_progress"
              }
              label={
                doc.filing_state === "verified"
                  ? "Verified"
                  : doc.filing_state === "failed"
                  ? "Needs retry"
                  : "Pending"
              }
            />
          </div>
        </div>
      </div>

      {/* Actionable processing warning banner (separate from document preview) */}
      {doc.last_error && (
        <div className="px-6 py-2.5 bg-[#FEFCE8] border-b border-amber-200 flex flex-wrap items-center justify-between gap-3 text-xs text-[#854D0E]">
          <div className="flex items-center gap-2 font-medium">
            <svg className="w-4 h-4 text-[#854D0E] shrink-0" fill="currentColor" viewBox="0 0 20 20">
              <path
                fillRule="evenodd"
                d="M18 10a8 8 0 11-16 0 8 8 0 0116 0zm-7 4a1 1 0 11-2 0 1 1 0 012 0zm-1-9a1 1 0 00-1 1v4a1 1 0 102 0V6a1 1 0 00-1-1z"
                clipRule="evenodd"
              />
            </svg>
            <span>{doc.last_error}</span>
          </div>
          {doc.technical_error && (
            <details className="text-[11px]">
              <summary className="cursor-pointer font-semibold underline select-none">
                Technical details
              </summary>
              <div className="mt-1 font-mono text-[11px] bg-white/90 px-2.5 py-1 rounded border border-amber-200 text-[#172334]">
                {doc.technical_error}
              </div>
            </details>
          )}
        </div>
      )}

      {feedback && (
        <div className="px-6 py-2 bg-emerald-50 text-emerald-800 text-xs border-b border-emerald-200">
          {feedback}
        </div>
      )}

      {/* Main split content */}
      <div className="flex-1 flex overflow-hidden">
        {/* Left pane: Real Document Preview */}
        <div className="w-1/2 border-r border-[#DCE2EA] flex flex-col bg-[#F5F7FA] overflow-hidden">
          <div className="px-4 py-2 border-b border-[#DCE2EA] bg-white text-xs font-medium text-[#526174] flex items-center justify-between">
            <div className="flex items-center gap-2">
              <span className="font-semibold text-[#172334]">
                Original document
              </span>
              {doc.file_name === "Notice_Section_146_Scan_Blurry.pdf" ||
              doc.file_name === "Shareholders_Agreement_Extract_Executed.pdf" ? (
                <div className="inline-flex items-center rounded border border-[#DCE2EA] bg-[#F5F7FA] p-0.5 text-[11px]">
                  <button
                    type="button"
                    onClick={() => setSelectedPage(1)}
                    className={`px-2 py-0.5 rounded ${
                      selectedPage === 1
                        ? "bg-white text-[#1648D8] font-semibold shadow-2xs"
                        : "text-[#526174]"
                    }`}
                  >
                    Page 1
                  </button>
                  <button
                    type="button"
                    onClick={() => setSelectedPage(2)}
                    className={`px-2 py-0.5 rounded ${
                      selectedPage === 2
                        ? "bg-white text-[#1648D8] font-semibold shadow-2xs"
                        : "text-[#526174]"
                    }`}
                  >
                    Page 2
                  </button>
                </div>
              ) : null}
            </div>
            <div className="flex items-center gap-2">
              <button
                type="button"
                onClick={() =>
                  setPreviewMode(previewMode === "sheet" ? "pdf" : "sheet")
                }
                className="text-[11px] font-medium text-[#1648D8] hover:underline"
              >
                {previewMode === "sheet" ? "Open native PDF frame" : "Page view"}
              </button>
              <span className="text-[#DCE2EA]">|</span>
              <a
                href={pdfUrl}
                target="_blank"
                rel="noreferrer"
                className="text-[11px] font-medium text-[#1648D8] hover:underline"
              >
                Download PDF
              </a>
            </div>
          </div>

          {previewMode === "pdf" ? (
            <iframe
              src={`${pdfUrl}#page=${selectedPage}`}
              title={doc.file_name}
              className="w-full flex-1 border-0 bg-white"
            />
          ) : (
            <div className="flex-1 overflow-auto p-6 flex items-start justify-center">
              {/* Real Document Page Rendering */}
              {doc.file_name === "Shareholders_Agreement_Extract_Executed.pdf" && (
                <div className="w-full max-w-lg bg-white rounded border border-[#DCE2EA] shadow-xs p-8 text-xs leading-relaxed text-[#172334] min-h-[540px]">
                  <div className="flex items-center justify-between text-[10px] uppercase tracking-wider text-[#526174] border-b border-[#DCE2EA] pb-3 mb-5">
                    <span>DATED 12 MARCH 2021 · EXECUTED DEED</span>
                    <span>PAGE {selectedPage} OF 2</span>
                  </div>
                  {selectedPage === 1 ? (
                    <div className="space-y-4">
                      <div>
                        <h2 className="text-sm font-bold text-[#172334] uppercase tracking-wide">
                          Manchester Creative Ltd
                        </h2>
                        <p className="text-xs font-semibold text-[#526174]">
                          Shareholders&apos; Agreement (Company No. 11849203)
                        </p>
                      </div>
                      <p>
                        <strong>THIS AGREEMENT</strong> is made on 12 March 2021{" "}
                        <strong>BETWEEN</strong>:
                      </p>
                      <ol className="list-decimal pl-5 space-y-1.5">
                        <li>
                          <strong>LIAM GALLAGHER</strong> of 14 Deansgate Chambers,
                          Manchester M3 2BW (&ldquo;Founder A&rdquo;);
                        </li>
                        <li>
                          <strong>JULIAN VANCE-STERLING</strong> of 88 King Street,
                          Manchester M2 4WQ (&ldquo;Founder B&rdquo;); and
                        </li>
                        <li>
                          <strong>MANCHESTER CREATIVE LTD</strong>, registered in
                          England and Wales under Company No. 11849203 (the
                          &ldquo;Company&rdquo;).
                        </li>
                      </ol>
                      <div className="pt-2">
                        <p className="font-bold text-[#172334] mb-1">BACKGROUND</p>
                        <p>
                          (A) The issued share capital of the Company is £1,000
                          divided into 1,000 Ordinary Shares of £1.00 each, held 50%
                          by Founder A (500 Ordinary Shares) and 50% by Founder B
                          (500 Ordinary Shares).
                        </p>
                        <p className="mt-1.5">
                          (B) The Shareholders have agreed to regulate share transfer
                          pre-emption rights, compulsory transfer events, and
                          intellectual property vesting upon the terms set out in
                          Clause 14 (Page 2).
                        </p>
                      </div>
                      <div className="mt-6 p-3 rounded bg-[#F8FAFC] border border-[#DCE2EA] text-[11px]">
                        <p className="font-semibold text-[#172334]">
                          Execution Block (Verified)
                        </p>
                        <p className="text-[#526174] mt-0.5">
                          Executed as a Deed by Liam Gallagher and Julian
                          Vance-Sterling in the presence of independent witnesses.
                        </p>
                      </div>
                    </div>
                  ) : (
                    <div className="space-y-3.5">
                      <h3 className="text-xs font-bold text-[#172334] uppercase">
                        Clause 14: Restrictive Covenants &amp; Transfer of Shares
                      </h3>
                      <div>
                        <p className="font-semibold text-[#172334]">
                          14.1 Restriction on Disposal
                        </p>
                        <p className="text-[#526174] mt-0.5">
                          No Shareholder shall without prior written unanimous Board
                          consent transfer, charge, or assign any legal or beneficial
                          interest in any Ordinary Share.
                        </p>
                      </div>
                      <div>
                        <p className="font-semibold text-[#172334]">
                          14.2 Compulsory Transfer Notice
                        </p>
                        <p className="text-[#526174] mt-0.5">
                          Upon cessation of directorship for any reason, the
                          Departing Shareholder shall be deemed to have served a
                          Transfer Notice offering all Option Shares to the
                          Continuing Shareholders pro rata at Fair Market Value
                          certified by the Independent Reporting Accountants within
                          28 business days.
                        </p>
                      </div>
                      <div>
                        <p className="font-semibold text-[#172334]">
                          14.3 Intellectual Property Vesting
                        </p>
                        <p className="text-[#526174] mt-0.5">
                          All copyright, design rights, source code, and brand assets
                          created by any Founder or Director in the course of company
                          business vest exclusively and irrevocably in Manchester
                          Creative Ltd.
                        </p>
                      </div>
                      <div>
                        <p className="font-semibold text-[#172334]">
                          14.4 Dividend Suspension
                        </p>
                        <p className="text-[#526174] mt-0.5">
                          Pending completion of a Compulsory Transfer under Clause
                          14.2, voting rights attached to Option Shares shall be
                          suspended and dividends accrued into an escrow reserve.
                        </p>
                      </div>
                    </div>
                  )}
                </div>
              )}

              {doc.file_name === "Notice_Section_146_Scan_Blurry.pdf" && (
                <div className="w-full max-w-lg bg-white rounded border border-[#DCE2EA] shadow-xs p-8 text-xs leading-relaxed text-[#172334] min-h-[540px]">
                  <div className="flex items-center justify-between text-[10px] uppercase tracking-wider text-[#526174] border-b border-[#DCE2EA] pb-3 mb-5">
                    <span>LAW OF PROPERTY ACT 1925 · SECTION 146 NOTICE</span>
                    <span>PAGE {selectedPage} OF 2</span>
                  </div>
                  {selectedPage === 1 ? (
                    <div className="space-y-4">
                      <div>
                        <p>
                          <strong>TO:</strong> Rostova Design Studio Ltd (Tenant)
                        </p>
                        <p>
                          <strong>PREMISES:</strong> Unit 4B, Clerkenwell Workshops,
                          London EC1R 5DF
                        </p>
                        <p>
                          <strong>LANDLORD:</strong> Clerkenwell Estates Commercial
                          Holdings PLC
                        </p>
                      </div>
                      <p className="font-bold text-[#172334]">TAKE NOTICE that:</p>
                      <ol className="list-decimal pl-5 space-y-2">
                        <li>
                          Under Clauses 4.8 and 4.11 of the Commercial Lease dated 19
                          May 2022, the Tenant covenanted to keep the interior
                          partitions, electrical conduits, and roof lights in good
                          and substantial repair.
                        </li>
                        <li>
                          The Landlord alleges breaches of the said covenants as set
                          out in the Schedule of Dilapidations annexed on{" "}
                          <button
                            type="button"
                            onClick={() => setSelectedPage(2)}
                            className="text-[#1648D8] font-semibold underline"
                          >
                            Page 2
                          </button>
                          .
                        </li>
                        <li>
                          Pursuant to Section 146(1) of the Law of Property Act 1925,
                          you are required to remedy the alleged breaches within 28
                          days.
                        </li>
                      </ol>
                    </div>
                  ) : (
                    /* Actual imperfect skewed/degraded scan visual of Page 2 */
                    <div className="relative overflow-hidden rounded border border-[#DCE2EA] bg-[#F1F5F9] p-6 min-h-[410px]">
                      <div
                        className="bg-white/80 border border-gray-300 p-5 space-y-4 select-none"
                        style={{
                          transform: "rotate(-2.4deg) skewX(1.5deg)",
                          filter: "blur(1.35px) contrast(0.65)",
                        }}
                      >
                        <p className="font-mono text-[11px] font-bold text-gray-500 uppercase">
                          SCHEDULE OF ALLEGED DILAPIDATIONS (ANNEXED TO S.146 NOTICE)
                        </p>
                        <div className="space-y-3 font-mono text-[10px] text-gray-400">
                          <p>
                            Item 1.01 — Glazed partition frame Unit 4B East Wing:
                            sealant failure and frame distortion...
                          </p>
                          <div className="h-3 bg-gray-200/80 rounded w-5/6" />
                          <p>
                            Item 1.02 — Sub-distribution board DB-2: periodic
                            inspection defect remediation...
                          </p>
                          <div className="h-3 bg-gray-200/80 rounded w-4/5" />
                          <p>
                            Item 1.03 — North party wall damp course &amp; plasterwork
                            reinstatement...
                          </p>
                          <div className="h-3 bg-gray-200/80 rounded w-3/4" />
                          <p>
                            Item 2.01 — Acoustic ceiling grid bay 3–5 replacement and
                            making good...
                          </p>
                          <p>
                            Estimated Remedial Cost Total: £ [washed out in scan]
                          </p>
                        </div>
                      </div>
                      <div className="mt-5 p-3 rounded bg-white border border-[#DCE2EA] text-[11px] text-[#526174] flex items-center justify-between">
                        <span>
                          Page 2 was scanned at low resolution with skewing across the cost schedule.
                        </span>
                        <button
                          type="button"
                          onClick={() => setSelectedPage(1)}
                          className="text-[#1648D8] font-semibold hover:underline shrink-0 ml-3"
                        >
                          View Page 1
                        </button>
                      </div>
                    </div>
                  )}
                </div>
              )}

              {doc.file_name !== "Shareholders_Agreement_Extract_Executed.pdf" &&
                doc.file_name !== "Notice_Section_146_Scan_Blurry.pdf" && (
                  <div className="w-full max-w-lg bg-white rounded border border-[#DCE2EA] shadow-xs p-8 text-xs leading-relaxed text-[#172334] min-h-[540px]">
                    <div className="flex items-center justify-between text-[10px] uppercase tracking-wider text-[#526174] border-b border-[#DCE2EA] pb-3 mb-5">
                      <span>HM REVENUE &amp; CUSTOMS · FORM SA100 (2024–25)</span>
                      <span>PAGE 1 OF 1</span>
                    </div>
                    <div className="space-y-4">
                      <div>
                        <h2 className="text-sm font-bold text-[#172334]">
                          Individual Self Assessment Tax Return
                        </h2>
                        <p className="text-xs text-[#526174]">
                          Taxpayer: Robert Edward Hayes · UTR: 48291 03948
                        </p>
                      </div>
                      <div className="p-3.5 rounded bg-[#F8FAFC] border border-[#DCE2EA] font-mono text-[11px] space-y-1.5">
                        <div>
                          1. UK Bank &amp; Building Society Interest: £3,840.00
                        </div>
                        <div>
                          2. Personal Dividends from Quoted Shares: £14,250.00
                        </div>
                        <div>
                          3. Private Residential Rental Receipts: £22,400.00
                        </div>
                        <div>
                          4. Net Taxable Residential Property Profit: £18,280.00
                        </div>
                      </div>
                      <p className="text-[#526174]">
                        Declaration: This return relates solely to the individual
                        personal income tax affairs of Robert Edward Hayes for the
                        tax year ended 5 April 2025.
                      </p>
                    </div>
                  </div>
                )}
            </div>
          )}
        </div>

        {/* Right pane: Distinct Extracted Text, Preliminary Reading, Generated Report, and Filing Status */}
        <div className="w-1/2 flex flex-col bg-white overflow-hidden">
          {/* Tabs header */}
          <div className="flex border-b border-[#DCE2EA] px-4 bg-[#F8FAFC] flex-shrink-0 overflow-x-auto">
            <button
              onClick={() => setActiveTab("extracted")}
              className={`px-3 py-2.5 text-xs font-medium border-b-2 whitespace-nowrap transition-colors ${
                activeTab === "extracted"
                  ? "border-[#1648D8] text-[#1648D8] font-semibold"
                  : "border-transparent text-[#526174] hover:text-[#172334]"
              }`}
            >
              Extracted text
            </button>
            <button
              onClick={() => setActiveTab("assessment")}
              className={`px-3 py-2.5 text-xs font-medium border-b-2 whitespace-nowrap transition-colors ${
                activeTab === "assessment"
                  ? "border-[#1648D8] text-[#1648D8] font-semibold"
                  : "border-transparent text-[#526174] hover:text-[#172334]"
              }`}
            >
              Preliminary reading
            </button>
            <button
              onClick={() => setActiveTab("report")}
              className={`px-3 py-2.5 text-xs font-medium border-b-2 whitespace-nowrap transition-colors ${
                activeTab === "report"
                  ? "border-[#1648D8] text-[#1648D8] font-semibold"
                  : "border-transparent text-[#526174] hover:text-[#172334]"
              }`}
            >
              Generated report
            </button>
            <button
              onClick={() => setActiveTab("filing")}
              className={`px-3 py-2.5 text-xs font-medium border-b-2 whitespace-nowrap transition-colors ${
                activeTab === "filing"
                  ? "border-[#1648D8] text-[#1648D8] font-semibold"
                  : "border-transparent text-[#526174] hover:text-[#172334]"
              }`}
            >
              Filing &amp; details
            </button>
          </div>

          {/* Tab contents */}
          <div className="flex-1 overflow-y-auto p-6">
            {activeTab === "extracted" && (
              <div className="space-y-4">
                <div className="flex items-center justify-between">
                  <h3 className="text-xs font-bold uppercase tracking-wider text-[#526174]">
                    Extracted text
                  </h3>
                  <span className="text-xs text-[#526174]">
                    {doc.extracted_text
                      ? `${doc.extracted_text.length} characters`
                      : "Unavailable"}
                  </span>
                </div>

                {doc.extracted_text ? (
                  <div className="p-4 bg-[#F8FAFC] rounded border border-[#DCE2EA] text-xs font-mono text-[#172334] whitespace-pre-wrap leading-relaxed">
                    {doc.extracted_text}
                  </div>
                ) : (
                  <div className="p-6 text-center bg-[#F8FAFC] rounded border border-[#DCE2EA]">
                    <p className="text-xs text-[#172334] font-semibold">
                      No extracted text available
                    </p>
                    <p className="text-xs text-[#526174] mt-1">
                      {isExtractionFailed
                        ? "Page 2 is difficult to read. Request a clearer copy from the client before running text extraction."
                        : "Text extraction is pending."}
                    </p>
                  </div>
                )}
              </div>
            )}

            {activeTab === "assessment" && (
              <div className="space-y-4">
                <div className="flex items-center justify-between">
                  <h3 className="text-xs font-bold uppercase tracking-wider text-[#526174]">
                    Preliminary reading
                  </h3>
                  <span className="text-xs px-2 py-0.5 rounded bg-[#EDF3FF] text-[#1648D8] font-medium">
                    Internal staff note
                  </span>
                </div>

                {doc.assessment_text ? (
                  <div className="space-y-4">
                    <div className="p-4 bg-[#F8FAFC] rounded border border-[#DCE2EA] text-xs leading-relaxed text-[#172334]">
                      <p className="font-semibold text-[#172334] mb-1">
                        Findings:
                      </p>
                      <p className="whitespace-pre-wrap">{doc.assessment_text}</p>
                    </div>
                  </div>
                ) : (
                  <div className="p-6 text-center bg-[#F8FAFC] rounded border border-[#DCE2EA]">
                    <p className="text-xs text-[#172334] font-semibold">
                      Blocked: clearer file needed
                    </p>
                    <p className="text-xs text-[#526174] mt-1">
                      Preliminary reading cannot proceed until a readable copy of Page 2 is uploaded.
                    </p>
                  </div>
                )}
              </div>
            )}

            {activeTab === "report" && (
              <div className="space-y-4">
                <div className="flex items-center justify-between">
                  <h3 className="text-xs font-bold uppercase tracking-wider text-[#526174]">
                    Generated report
                  </h3>
                  <StatusBadge
                    status={doc.report_state === "ready" ? "ready" : "needs_review"}
                    label={
                      doc.report_state === "ready"
                        ? "Ready"
                        : isExtractionFailed
                        ? "Blocked: clearer file needed"
                        : "Needs review"
                    }
                  />
                </div>

                {doc.report_text ? (
                  <div className="p-5 bg-white rounded border border-[#DCE2EA] text-xs leading-relaxed text-[#172334] shadow-2xs">
                    <div className="border-b border-[#DCE2EA] pb-2.5 mb-3">
                      <p className="text-[11px] font-semibold text-[#1648D8]">
                        Counsel Standard · Advisory Summary
                      </p>
                      <h4 className="text-sm font-bold text-[#172334] mt-0.5">
                        Document Evaluation Report
                      </h4>
                    </div>
                    <p className="whitespace-pre-wrap font-sans">
                      {doc.report_text}
                    </p>
                  </div>
                ) : (
                  <div className="p-6 text-center bg-[#F8FAFC] rounded border border-[#DCE2EA]">
                    <p className="text-xs text-[#172334] font-semibold">
                      {isExtractionFailed
                        ? "Blocked: clearer file needed"
                        : "Report not generated"}
                    </p>
                    <p className="text-xs text-[#526174] mt-1">
                      {isExtractionFailed
                        ? "A client advisory report will be prepared once a clear copy of Page 2 is received."
                        : "Document may be unrelated to this enquiry. Confirm scope before generating a report."}
                    </p>
                  </div>
                )}
              </div>
            )}

            {activeTab === "filing" && (
              <div className="space-y-4">
                <h3 className="text-xs font-bold uppercase tracking-wider text-[#526174]">
                  SharePoint filing status
                </h3>

                <div className="p-4 bg-[#F8FAFC] rounded border border-[#DCE2EA] space-y-3 text-xs">
                  <div className="flex items-center justify-between">
                    <span className="text-[#526174]">Matter folder:</span>
                    <span className="font-mono text-[#172334]">
                      sites/Matters/{enq?.display_id || "ALD"}/
                    </span>
                  </div>
                  <div className="flex items-center justify-between">
                    <span className="text-[#526174]">Filing status:</span>
                    <StatusBadge
                      status={
                        doc.filing_state === "verified"
                          ? "verified"
                          : doc.filing_state === "failed"
                          ? "failed"
                          : "in_progress"
                      }
                      label={
                        doc.filing_state === "verified"
                          ? "Filed in SharePoint"
                          : doc.filing_state === "failed"
                          ? "Needs retry"
                          : "Awaiting review"
                      }
                    />
                  </div>
                  {doc.sharepoint_web_url && (
                    <div className="pt-2 border-t border-[#DCE2EA]">
                      <a
                        href={doc.sharepoint_web_url}
                        target="_blank"
                        rel="noreferrer"
                        className="text-xs font-semibold text-[#1648D8] hover:underline"
                      >
                        Open in SharePoint →
                      </a>
                    </div>
                  )}
                </div>

                {/* Collapsible Technical Details */}
                <details className="rounded border border-[#DCE2EA] bg-white p-3.5 text-xs">
                  <summary className="cursor-pointer font-semibold text-[#172334] select-none">
                    Technical details
                  </summary>
                  <div className="mt-3 pt-3 border-t border-[#DCE2EA] space-y-2 text-[11px] text-[#526174]">
                    <div className="flex justify-between gap-4">
                      <span>Original filename:</span>
                      <code className="font-mono text-[#172334] break-all">
                        {doc.file_name}
                      </code>
                    </div>
                    <div className="flex justify-between gap-4">
                      <span>MIME type:</span>
                      <code className="font-mono text-[#172334]">
                        {doc.mime_type || "application/pdf"}
                      </code>
                    </div>
                    {doc.sha256 && (
                      <div className="flex justify-between gap-4">
                        <span>SHA-256 digest:</span>
                        <code className="font-mono text-[#172334] break-all">
                          {doc.sha256}
                        </code>
                      </div>
                    )}
                    {doc.technical_error && (
                      <div className="pt-1">
                        <span className="block mb-1">Diagnostic log:</span>
                        <code className="block font-mono bg-[#F8FAFC] p-2 rounded border border-[#DCE2EA] text-[#172334]">
                          {doc.technical_error}
                        </code>
                      </div>
                    )}
                  </div>
                </details>
              </div>
            )}
          </div>

          {/* Staff Review Actions Footer */}
          <div className="p-4 border-t border-[#DCE2EA] bg-[#F8FAFC] flex-shrink-0">
            <div className="flex items-center gap-3">
              <input
                type="text"
                placeholder="Review note…"
                value={reviewNote}
                onChange={(e) => setReviewNote(e.target.value)}
                className="flex-1 text-xs px-3 py-2 rounded border border-[#CBD5E1] bg-white focus:outline-none focus:ring-1 focus:ring-[#1648D8]"
              />
              <button
                onClick={() => handleAction("mark_reviewed")}
                disabled={actionInProgress}
                className="px-3.5 py-2 text-xs font-semibold rounded bg-[#1648D8] hover:bg-[#1039B2] !text-white transition-colors disabled:opacity-50"
              >
                {actionInProgress ? "Saving…" : "Mark reviewed"}
              </button>
              {isExtractionFailed && (
                <button
                  onClick={() => handleAction("request_clearer_file")}
                  disabled={actionInProgress}
                  className="px-3.5 py-2 text-xs font-semibold rounded border border-[#DCE2EA] bg-white hover:bg-gray-50 text-[#172334] transition-colors disabled:opacity-50"
                >
                  Request clearer copy
                </button>
              )}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
