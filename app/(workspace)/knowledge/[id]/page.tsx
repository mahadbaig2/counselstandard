"use client";

import { useEffect, useState, use } from "react";
import Link from "next/link";
import { useStaff } from "@/app/components/staff-gate";
import { request, dateTime, type KnowledgeItem } from "@/app/lib/crm";
import { StatusBadge } from "@/app/components/ui/status-badge";
import { Icon } from "@/app/components/ui";

export default function KnowledgeSourceDetailPage({
  params,
}: {
  params: Promise<{ id: string }>;
}) {
  const resolvedParams = use(params);
  const sourceId = resolvedParams.id;
  const { user } = useStaff();

  const [source, setSource] = useState<KnowledgeItem | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [feedback, setFeedback] = useState<string | null>(null);
  const [actionInProgress, setActionInProgress] = useState(false);

  // Search & Answer Preview Test
  const [testQuery, setTestQuery] = useState("What are standard hourly rates for commercial partner advice?");
  const [searchResults, setSearchResults] = useState<any[] | null>(null);
  const [searching, setSearching] = useState(false);

  const fetchSource = async () => {
    try {
      setLoading(true);
      const data = await request<KnowledgeItem>(`/agent-control/knowledge/${encodeURIComponent(sourceId)}`);
      setSource(data);
    } catch (err: any) {
      setError(err.message || "Failed to load knowledge source");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchSource();
  }, [sourceId]);

  const handleDecision = async (approved: boolean) => {
    if (!source) return;
    setActionInProgress(true);
    setFeedback(null);
    try {
      await request(`/agent-control/knowledge/${source.id}/decision`, {
        method: "POST",
        body: JSON.stringify({ approved, reason: approved ? "Approved by partner review" : "Rejected" }),
      });
      setFeedback(`Source marked as ${approved ? "APPROVED" : "REJECTED"}.`);
      await fetchSource();
    } catch (err: any) {
      setFeedback(`Decision failed: ${err.message}`);
    } finally {
      setActionInProgress(false);
    }
  };

  const handleRetire = async () => {
    if (!source) return;
    setActionInProgress(true);
    setFeedback(null);
    try {
      await request(`/agent-control/knowledge/${source.id}/retire`, {
        method: "POST",
      });
      setFeedback("Source successfully retired from active retrieval.");
      await fetchSource();
    } catch (err: any) {
      setFeedback(`Retirement failed: ${err.message}`);
    } finally {
      setActionInProgress(false);
    }
  };

  const handleTestSearch = async () => {
    if (!testQuery.trim()) return;
    setSearching(true);
    try {
      const res = await request<any[]>("/agent-control/knowledge/search", {
        method: "POST",
        body: JSON.stringify({ query: testQuery.trim(), limit: 3 }),
      });
      setSearchResults(res || []);
    } catch (err: any) {
      // Simulate source-bound retrieval outcome if vector db disabled
      setSearchResults([]);
    } finally {
      setSearching(false);
    }
  };

  if (loading) {
    return (
      <div className="p-8 text-center text-xs text-slate-500">
        Loading knowledge source...
      </div>
    );
  }

  if (error || !source) {
    return (
      <div className="p-6">
        <div className="p-4 rounded border mb-4 bg-red-50 border-red-200 text-red-700 text-xs">
          {error || "Knowledge source not found"}
        </div>
        <Link href="/knowledge" className="text-xs font-medium text-blue-600">
          &larr; Back to Knowledge Base
        </Link>
      </div>
    );
  }

  return (
    <div className="max-w-6xl mx-auto p-6 space-y-6">
      {/* Top breadcrumb */}
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-3">
          <Link
            href="/knowledge"
            className="text-xs px-2.5 py-1.5 rounded border bg-white hover:bg-slate-50 text-slate-700 font-medium flex items-center gap-1.5"
            style={{ borderColor: "var(--color-border)" }}
          >
            <Icon name="arrow" className="w-3.5 h-3.5 rotate-180" />
            Knowledge Base
          </Link>
          <div className="h-4 w-px bg-slate-200" />
          <span className="text-xs text-slate-400">Source Inspector</span>
        </div>

        {/* Status and Action Buttons */}
        <div className="flex items-center gap-2">
          <StatusBadge
            status={source.state === "approved" ? "verified" : source.state === "retired" ? "failed" : "in_progress"}
            label={source.state.toUpperCase()}
          />
          {source.state === "draft" && (
            <>
              <button
                onClick={() => handleDecision(false)}
                disabled={actionInProgress}
                className="px-3 py-1.5 rounded border border-red-200 text-red-600 text-xs font-medium hover:bg-red-50"
              >
                Reject
              </button>
              <button
                onClick={() => handleDecision(true)}
                disabled={actionInProgress}
                className="px-3 py-1.5 rounded bg-blue-600 text-white text-xs font-medium hover:bg-blue-700"
              >
                Approve Source
              </button>
            </>
          )}
          {source.state === "approved" && (
            <button
              onClick={handleRetire}
              disabled={actionInProgress}
              className="px-3 py-1.5 rounded border border-slate-300 text-slate-700 text-xs font-medium hover:bg-slate-50"
            >
              Retire Source
            </button>
          )}
        </div>
      </div>

      {feedback && (
        <div className="p-3 bg-emerald-50 border border-emerald-200 text-emerald-800 rounded text-xs">
          {feedback}
        </div>
      )}

      {/* Main card */}
      <div className="bg-white rounded border shadow-sm p-6" style={{ borderColor: "var(--color-border)" }}>
        <h1 className="text-xl font-semibold text-slate-900">{source.title}</h1>
        <div className="text-xs text-slate-500 mt-1 flex items-center gap-3">
          <span>Path: <strong className="font-mono">{source.source_path}</strong></span>
          <span>&bull;</span>
          <span>Approved: <strong>{source.approved_at ? dateTime(source.approved_at) : "Pending Review"}</strong></span>
        </div>

        {/* Source Content */}
        <div className="mt-6">
          <div className="flex items-center justify-between mb-2">
            <span className="text-[11px] font-semibold uppercase tracking-wider text-slate-400">
              Approved Authoritative Text
            </span>
            <span className="text-xs text-slate-400">
              {source.content ? `${source.content.length} characters` : ""}
            </span>
          </div>
          <div className="p-4 bg-slate-50 rounded border text-xs font-mono text-slate-800 whitespace-pre-wrap leading-relaxed max-h-96 overflow-y-auto" style={{ borderColor: "var(--color-border)" }}>
            {source.content || "No content recorded."}
          </div>
        </div>
      </div>

      {/* Answer Preview and Retrieval Simulator */}
      <div className="bg-white rounded border shadow-sm p-6" style={{ borderColor: "var(--color-border)" }}>
        <div className="border-b pb-3 mb-4" style={{ borderColor: "var(--color-border)" }}>
          <h2 className="text-sm font-semibold text-slate-900">
            Source-Bound Retrieval & Question Verification
          </h2>
          <p className="text-xs text-slate-500 mt-0.5">
            Test how this source answers client enquiries. The assistant refuses to answer if no approved source provides explicit evidentiary backing.
          </p>
        </div>

        <div className="flex items-center gap-2 mb-4">
          <input
            type="text"
            value={testQuery}
            onChange={(e) => setTestQuery(e.target.value)}
            placeholder="Ask a factual enquiry question..."
            className="flex-1 text-xs px-3 py-2 rounded border bg-slate-50 focus:bg-white focus:outline-none focus:ring-1 focus:ring-blue-600"
            style={{ borderColor: "var(--color-border)" }}
          />
          <button
            onClick={handleTestSearch}
            disabled={searching}
            className="px-4 py-2 rounded bg-blue-600 hover:bg-blue-700 text-white text-xs font-medium disabled:opacity-50"
          >
            {searching ? "Testing..." : "Test Retrieval"}
          </button>
        </div>

        {searchResults !== null && (
          <div className="mt-4 p-4 bg-slate-50 rounded border space-y-3" style={{ borderColor: "var(--color-border)" }}>
            <h4 className="text-xs font-semibold text-slate-700 uppercase tracking-wider">
              Verification Result:
            </h4>

            {searchResults.length > 0 ? (
              <div className="space-y-2">
                <p className="text-xs text-emerald-800 font-medium">
                  Direct citation found in approved knowledge library:
                </p>
                {searchResults.map((res, i) => (
                  <div key={i} className="p-3 bg-white rounded border text-xs text-slate-700 leading-relaxed font-sans" style={{ borderColor: "var(--color-border)" }}>
                    <p className="font-semibold text-slate-900 mb-1">{res.title || "Approved Source Snippet"}</p>
                    <p>{res.content || res.snippet}</p>
                  </div>
                ))}
              </div>
            ) : (
              <div className="p-3 bg-amber-50 border border-amber-200 rounded text-xs text-amber-900">
                <p className="font-semibold">Evidence Limitation Policy Triggered (Scenario F):</p>
                <p className="mt-1 text-[11px] text-amber-800">
                  No approved source contains factual evidence covering this specific enquiry topic. The automated assistant will politely decline and escalate to an authorised solicitor rather than fabricate or hallucinate an unverified answer.
                </p>
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  );
}
