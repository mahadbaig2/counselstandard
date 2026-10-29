"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { useStaff } from "@/app/components/staff-gate";
import { request, dateTime, type KnowledgeItem } from "@/app/lib/crm";
import { StatusBadge } from "@/app/components/ui/status-badge";
import { Icon } from "@/app/components/ui";

export default function KnowledgePage() {
  const { user } = useStaff();
  const [sources, setSources] = useState<KnowledgeItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [filterState, setFilterState] = useState<string>("all");
  const [search, setSearch] = useState("");
  const [showAddModal, setShowAddModal] = useState(false);
  const [newTitle, setNewTitle] = useState("");
  const [newContent, setNewContent] = useState("");
  const [creating, setCreating] = useState(false);
  const [feedback, setFeedback] = useState<string | null>(null);

  const fetchKnowledge = async () => {
    try {
      setLoading(true);
      const data = await request<KnowledgeItem[]>("/agent-control/knowledge");
      setSources(data);
    } catch (err: any) {
      console.error("Failed to fetch knowledge:", err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchKnowledge();
  }, []);

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!newTitle.trim() || !newContent.trim()) return;
    setCreating(true);
    setFeedback(null);
    try {
      await request("/agent-control/knowledge/text", {
        method: "POST",
        body: JSON.stringify({
          title: newTitle.trim(),
          content: newContent.trim(),
        }),
      });
      setShowAddModal(false);
      setNewTitle("");
      setNewContent("");
      setFeedback("Draft knowledge source created and submitted for review.");
      await fetchKnowledge();
    } catch (err: any) {
      setFeedback(`Failed to create source: ${err.message}`);
    } finally {
      setCreating(false);
    }
  };

  const filtered = sources.filter((s) => {
    if (filterState !== "all" && s.state !== filterState) return false;
    if (search.trim()) {
      const q = search.toLowerCase();
      return s.title.toLowerCase().includes(q) || s.source_path.toLowerCase().includes(q);
    }
    return true;
  });

  return (
    <div className="max-w-6xl mx-auto p-6 space-y-6">
      {/* Page Header */}
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-xl font-semibold text-slate-900">Approved Knowledge Base</h1>
          <p className="text-xs text-slate-500 mt-1">
            Authoritative legal fee schedules, practice jurisdiction rules, and commercial guidelines for client communications.
          </p>
        </div>
        <button
          onClick={() => setShowAddModal(true)}
          className="px-3.5 py-1.5 rounded bg-blue-600 hover:bg-blue-700 text-white text-xs font-medium transition-colors flex items-center gap-1.5"
        >
          <Icon name="link" className="w-3.5 h-3.5" />
          Add Knowledge Source
        </button>
      </div>

      {feedback && (
        <div className="p-3 bg-emerald-50 border border-emerald-200 text-emerald-800 rounded text-xs">
          {feedback}
        </div>
      )}

      {/* Filter toolbar */}
      <div className="bg-white rounded border p-3 flex items-center justify-between gap-4" style={{ borderColor: "var(--color-border)" }}>
        <div className="flex items-center gap-1 text-xs">
          {[
            { id: "all", label: "All Sources" },
            { id: "approved", label: "Approved" },
            { id: "draft", label: "Draft / Pending" },
            { id: "retired", label: "Retired" },
          ].map((tab) => (
            <button
              key={tab.id}
              onClick={() => setFilterState(tab.id)}
              className={`px-3 py-1.5 rounded font-medium transition-colors ${
                filterState === tab.id
                  ? "bg-blue-600 text-white"
                  : "text-slate-600 hover:bg-slate-100"
              }`}
            >
              {tab.label}
            </button>
          ))}
        </div>

        <div className="w-64">
          <input
            type="text"
            placeholder="Search sources by title or path..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            className="w-full text-xs px-3 py-1.5 rounded border bg-slate-50 focus:bg-white focus:outline-none focus:ring-1 focus:ring-blue-600"
            style={{ borderColor: "var(--color-border)" }}
          />
        </div>
      </div>

      {/* Sources Table */}
      <div className="bg-white rounded border shadow-sm overflow-hidden" style={{ borderColor: "var(--color-border)" }}>
        <table className="w-full text-left text-xs">
          <thead>
            <tr className="bg-slate-50/70 border-b text-slate-500 font-medium" style={{ borderColor: "var(--color-border)" }}>
              <th className="py-2.5 px-6">Source Title</th>
              <th className="py-2.5 px-4">Repository Path</th>
              <th className="py-2.5 px-4">Approval State</th>
              <th className="py-2.5 px-4">Last Approved / Synced</th>
              <th className="py-2.5 px-6 text-right">Actions</th>
            </tr>
          </thead>
          <tbody className="divide-y" style={{ borderColor: "var(--color-border)" }}>
            {loading ? (
              <tr>
                <td colSpan={5} className="py-8 text-center text-slate-400 text-xs">
                  Loading knowledge sources...
                </td>
              </tr>
            ) : filtered.length === 0 ? (
              <tr>
                <td colSpan={5} className="py-8 text-center text-slate-400 text-xs">
                  No knowledge sources found matching your criteria.
                </td>
              </tr>
            ) : (
              filtered.map((s) => (
                <tr key={s.id} className="hover:bg-slate-50 transition-colors">
                  <td className="py-3 px-6">
                    <Link
                      href={`/knowledge/${s.id}`}
                      className="font-medium text-blue-600 hover:underline block"
                    >
                      {s.title}
                    </Link>
                  </td>
                  <td className="py-3 px-4 font-mono text-[11px] text-slate-500">
                    {s.source_path}
                  </td>
                  <td className="py-3 px-4">
                    <StatusBadge
                      status={s.state === "approved" ? "verified" : s.state === "retired" ? "failed" : "in_progress"}
                      label={s.state.toUpperCase()}
                    />
                  </td>
                  <td className="py-3 px-4 text-slate-500">
                    {s.approved_at ? dateTime(s.approved_at) : s.synced_at ? dateTime(s.synced_at) : "Pending Review"}
                  </td>
                  <td className="py-3 px-6 text-right">
                    <Link
                      href={`/knowledge/${s.id}`}
                      className="text-xs font-medium text-slate-600 hover:text-blue-600 px-2 py-1 rounded border hover:bg-slate-50"
                      style={{ borderColor: "var(--color-border)" }}
                    >
                      Inspect Source
                    </Link>
                  </td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>

      {/* Add Source Modal */}
      {showAddModal && (
        <div className="fixed inset-0 z-50 bg-black/40 flex items-center justify-center p-4">
          <div className="bg-white rounded-lg shadow-xl max-w-xl w-full p-6 text-xs space-y-4">
            <div className="flex items-center justify-between border-b pb-3" style={{ borderColor: "var(--color-border)" }}>
              <h3 className="text-sm font-semibold text-slate-900">Add Draft Knowledge Source</h3>
              <button
                onClick={() => setShowAddModal(false)}
                className="text-slate-400 hover:text-slate-600 font-bold"
              >
                &times;
              </button>
            </div>

            <form onSubmit={handleCreate} className="space-y-4">
              <div>
                <label className="block font-medium text-slate-700 mb-1">Source Title</label>
                <input
                  type="text"
                  required
                  value={newTitle}
                  onChange={(e) => setNewTitle(e.target.value)}
                  placeholder="e.g. Commercial Litigation Fee Structure 2026"
                  className="w-full px-3 py-2 rounded border bg-slate-50 focus:bg-white focus:outline-none focus:ring-1 focus:ring-blue-600"
                  style={{ borderColor: "var(--color-border)" }}
                />
              </div>

              <div>
                <label className="block font-medium text-slate-700 mb-1">Knowledge Content (Markdown / Text)</label>
                <textarea
                  required
                  rows={6}
                  value={newContent}
                  onChange={(e) => setNewContent(e.target.value)}
                  placeholder="Enter verifiable factual guidance, fee caps, hourly rates, or practice procedures..."
                  className="w-full px-3 py-2 rounded border bg-slate-50 focus:bg-white focus:outline-none focus:ring-1 focus:ring-blue-600 font-mono text-[11px]"
                  style={{ borderColor: "var(--color-border)" }}
                />
              </div>

              <div className="p-3 bg-blue-50 border border-blue-200 rounded text-blue-900 text-[11px]">
                <strong>Governance Rule:</strong> Newly created knowledge sources require explicit partner sign-off before becoming eligible for assistant retrieval.
              </div>

              <div className="flex items-center justify-end gap-2 pt-2">
                <button
                  type="button"
                  onClick={() => setShowAddModal(false)}
                  className="px-3.5 py-1.5 rounded border text-slate-700 hover:bg-slate-50"
                  style={{ borderColor: "var(--color-border)" }}
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={creating}
                  className="px-4 py-1.5 rounded bg-blue-600 hover:bg-blue-700 text-white font-medium disabled:opacity-50"
                >
                  {creating ? "Submitting..." : "Save Draft Source"}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
