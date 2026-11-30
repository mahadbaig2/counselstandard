"use client";

import { useEffect, useState } from "react";
import { WhatsAppInbox } from "./whatsapp-inbox";
import { Badge, Button } from "./ui";
import type { AgentOverview } from "./management-dashboard";
import { dateTime, label, request } from "../lib/crm";

type Overview = AgentOverview;
type AgentRun = { id: string; specialist: string; state: string; summary: string | null; created_at: string };
type Approval = { id: string; conversation_id: string; draft: string; kind: string; requested_at: string };
type Knowledge = { id: string; title: string; source_path: string; state: string; content: string; synced_at: string;
  review_metadata?: { review_notes?: string; entity?: string; audience?: string; source_refs?: { title: string; url: string }[] } };
type Readiness = { checks: { name: string; ready: boolean }[]; manual_checks: string[];
  queue: { provider: string; state: string; count: number; oldest_age_seconds: number }[];
  last_inbound_at: string | null; last_confirmed_delivery_at: string | null };

function AgentControlPanel({ userId, revision, canApprove, canViewMetrics, mode = "control" }: {
  mode?: "control" | "inbox"; userId: string; revision: number; canApprove: boolean; canViewMetrics: boolean; canAssign: boolean;
}) {
  const [overview, setOverview] = useState<Overview | null>(null);
  const [readiness, setReadiness] = useState<Readiness | null>(null);
  const [runs, setRuns] = useState<AgentRun[]>([]);
  const [approvals, setApprovals] = useState<Approval[]>([]);
  const [knowledge, setKnowledge] = useState<Knowledge[]>([]);
  const [sourcePath, setSourcePath] = useState("");
  const [knowledgeTitle, setKnowledgeTitle] = useState("");
  const [knowledgeText, setKnowledgeText] = useState("");
  const [searchQuery, setSearchQuery] = useState("");
  const [searchResults, setSearchResults] = useState<{ id: string; title: string; content: string; similarity: number }[]>([]);
  const [error, setError] = useState("");
  const [refresh, setRefresh] = useState(0);
  const [busy, setBusy] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    if (canViewMetrics) {
      request<Overview>("/api/agent-control/overview", userId)
        .then((summary) => { if (active) setOverview(summary); }).catch(() => {});
      if (mode === "control") request<AgentRun[]>("/api/agent-control/runs", userId)
        .then((activity) => { if (active) setRuns(activity); }).catch(() => {});
      if (mode === "control") request<Readiness>("/api/agent-control/readiness", userId)
        .then((state) => { if (active) setReadiness(state); }).catch(() => {});
    }
    if (canApprove) {
      request<Approval[]>("/api/agent-control/approvals", userId)
        .then((items) => { if (active) setApprovals(items); })
        .catch(() => { if (active) setApprovals([]); });
      if (mode === "control") request<Knowledge[]>("/api/agent-control/knowledge", userId)
        .then((items) => { if (active) setKnowledge(items); })
        .catch(() => { if (active) setKnowledge([]); });
    }
    return () => { active = false; };
  }, [userId, revision, refresh, canApprove, canViewMetrics, mode]);

  useEffect(() => {
    const timer = setInterval(() => { if (document.visibilityState === "visible") setRefresh((value) => value + 1); }, mode === "inbox" ? 10000 : 30000);
    return () => clearInterval(timer);
  }, [mode]);

  async function decide(id: string, approved: boolean) {
    setBusy(id); setError("");
    try {
      await request(`/api/agent-control/approvals/${id}/decision`, userId, {
        method: "POST", body: JSON.stringify({ approved }),
      });
      setRefresh((value) => value + 1);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Decision could not be saved.");
    } finally { setBusy(null); }
  }

  async function syncKnowledge() {
    setBusy("knowledge"); setError("");
    try {
      await request("/api/agent-control/knowledge/sync", userId, {
        method: "POST", body: JSON.stringify({ path: sourcePath.trim() }),
      });
      setSourcePath(""); setRefresh((value) => value + 1);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Document could not be imported.");
    } finally { setBusy(null); }
  }

  async function saveKnowledgeText() {
    setBusy("knowledge"); setError("");
    try {
      await request("/api/agent-control/knowledge/text", userId, { method: "POST",
        body: JSON.stringify({ title: knowledgeTitle.trim(), source_path: sourcePath.trim(), content: knowledgeText.trim() }) });
      setKnowledgeText(""); setKnowledgeTitle(""); setRefresh((value) => value + 1);
    } catch (cause) { setError(cause instanceof Error ? cause.message : "Could not save knowledge."); }
    finally { setBusy(null); }
  }

  async function previewUpload(file?: File) {
    if (!file) return;
    if (file.size > 2000000) { setError("Choose a file no larger than 2 MB."); return; }
    setBusy("upload"); setError("");
    try {
      const encoded = await new Promise<string>((resolve, reject) => {
        const reader = new FileReader(); reader.onerror = reject;
        reader.onload = () => resolve(String(reader.result).split(",")[1]); reader.readAsDataURL(file);
      });
      const result = await request<{ title: string; content: string }>("/api/agent-control/knowledge/preview-upload", userId,
        { method: "POST", body: JSON.stringify({ name: file.name, data: encoded }) });
      setKnowledgeTitle(result.title); setKnowledgeText(result.content); setSourcePath(`upload:${file.name}`);
    } catch (cause) { setError(cause instanceof Error ? cause.message : "Document preview failed."); }
    finally { setBusy(null); }
  }

  async function searchKnowledge() {
    setBusy("search"); setError("");
    try {
      setSearchResults(await request("/api/agent-control/knowledge/search", userId, { method: "POST",
        body: JSON.stringify({ query: searchQuery, include_mock: true }) }));
    } catch (cause) { setError(cause instanceof Error ? cause.message : "Search unavailable."); }
    finally { setBusy(null); }
  }

  async function decideKnowledge(id: string, action: "approve" | "reject" | "retire" | "index") {
    setBusy(id); setError("");
    try {
      await request(`/api/agent-control/knowledge/${id}/${action === "retire" || action === "index" ? action : "decision"}`, userId, {
        method: "POST", ...(action !== "retire" && action !== "index" ? { body: JSON.stringify({ approved: action === "approve" }) } : {}),
      });
      setRefresh((value) => value + 1);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Knowledge decision could not be saved.");
    } finally { setBusy(null); }
  }

  const visibleApprovals = approvals;
  return <section className={`counsel-panel agent-centre agent-centre-${mode}`} aria-labelledby="agent-control-heading">
    <div className="operations-heading">
      <div><h2 id="agent-control-heading">{mode === "inbox" ? "Conversations and replies" : "Agent control centre"}</h2>
        <p>Automatic routine replies, verified knowledge and staff escalations.</p></div>
      <Badge tone={overview?.agents_enabled ? "success" : "neutral"}>{overview?.agents_enabled ? "Agents enabled" : "Agents inactive / unknown"}</Badge>
    </div>
    {canViewMetrics && !overview && <p role="status">Loading agent controls…</p>}
    {<>
      {overview && <div className="agent-control-metrics">
        <span><strong>{overview.open_conversations}</strong> open conversations</span>
        <span><strong>{overview.pending_approvals}</strong> awaiting approval</span>
        <span><strong>{overview.failed_events + overview.failed_jobs}</strong> items needing review</span>
        <span>Outbound: <strong>{overview.meta_outbound_enabled ? (overview.auto_reply_enabled ? "Routine replies automatic" : "Approval required") : "Disabled"}</strong></span>
      </div>}
      {mode === "control" && canViewMetrics && <div className="agent-activity-grid">
        {overview?.specialists?.map((item) => <article className="agent-status-card" key={item.name}><h3>{label(item.name)} agent</h3><Badge tone={item.enabled ? "success" : "neutral"}>{item.enabled ? "Ready for work" : "Disabled"}</Badge>
          <p>{item.name === "supervisor" ? "Checks routine replies and escalates unknown or consequential requests." : "Handles routine enquiries or prepares specialist work for review."}</p></article>)}
        <div className="agent-run-history"><h3>Recent activity</h3>{runs.length === 0 && <p>No specialist runs yet.</p>}
          {runs.map((run) => <div key={run.id} className="agent-control-item"><strong>{label(run.specialist)} agent</strong> · {label(run.state)}<p>{run.summary || "No summary available"}</p><small>{dateTime(run.created_at)}</small></div>)}
        </div>
      </div>}
      {readiness && mode === "control" && <div className="agent-approval-list">
        <h3>Operations & readiness</h3>
        <p>Last inbound: {readiness.last_inbound_at ? dateTime(readiness.last_inbound_at) : "Not yet recorded"} · Last confirmed delivery: {readiness.last_confirmed_delivery_at ? dateTime(readiness.last_confirmed_delivery_at) : "Not yet recorded"}</p>
        {readiness.queue.some((item) => ["failed", "blocked", "review"].includes(item.state) || item.oldest_age_seconds > 300) &&
          <p role="status">Attention needed: some jobs require review or have been waiting over five minutes. Open Integration operations for recovery.</p>}
        <div className="integration-actions">{readiness.checks.map((check) => <Badge key={check.name} tone={check.ready ? "success" : "neutral"}>{check.name}: {check.ready ? "Configured" : "Pending"}</Badge>)}</div>
        {readiness.queue.map((item) => <p key={`${item.provider}:${item.state}`}>{label(item.provider)} · {label(item.state)}: {item.count} · oldest {Math.round(item.oldest_age_seconds / 60)} minutes</p>)}
        <details><summary>Production release checks</summary><ul>{readiness.manual_checks.map((item) => <li key={item}>{item}</li>)}</ul></details>
      </div>}
      {canApprove && <div className="agent-approval-list"><h3>Supervisor approvals · Not sent</h3>
        {visibleApprovals.length === 0 && <p>No drafts awaiting review{mode === "inbox" ? " for this conversation" : ""}.</p>}
        {visibleApprovals.map((item) => <div key={item.id} className="approval-preview"><p>{item.draft}</p><span className="cell-meta">Requested {dateTime(item.requested_at)}</span>
          <div className="integration-actions"><Button variant="primary" disabled={busy !== null || (item.kind !== "internal_review" && !overview?.meta_outbound_enabled)} onClick={() => void decide(item.id, true)}>{item.kind === "internal_review" ? "Mark internal draft reviewed" : "Approve and queue send"}</Button>
            <Button disabled={busy !== null} onClick={() => void decide(item.id, false)}>Reject</Button></div>
        </div>)}
      </div>}
      {mode === "control" && canApprove && <div className="agent-approval-list">
        <h3>Approved knowledge</h3>
        <p>Add company text or import an approved SharePoint source. Approval creates vector embeddings; only current approved sources can answer enquiries.</p>
        <div className="integration-actions">
          <input aria-label="Approved SharePoint document path" placeholder="SharePoint document path" value={sourcePath}
            onChange={(event) => setSourcePath(event.target.value)} />
          <Button disabled={busy !== null || !sourcePath.trim()} onClick={() => void syncKnowledge()}>Import for review</Button>
        </div>
        <details><summary>Add company information</summary>
          <label>Upload a document for preview<input type="file" accept=".txt,.md,.csv,.docx,.pdf" disabled={busy !== null}
            onChange={(event) => void previewUpload(event.target.files?.[0])} /></label>
          <p>Up to 2 MB. Check extracted text before saving; saving creates a draft, not an approved answer.</p>
          {busy === "upload" && <p role="status">Extracting document text…</p>}
          <label>Title<input value={knowledgeTitle} onChange={(event) => setKnowledgeTitle(event.target.value)} /></label>
          <p>Use the source field above for its document reference or website URL. Use a <code>mock:</code> reference for fictional test data.</p>
          <label>Source text<textarea rows={6} value={knowledgeText} onChange={(event) => setKnowledgeText(event.target.value)} /></label>
          <Button disabled={busy !== null || !knowledgeText.trim() || !knowledgeTitle.trim() || !sourcePath.trim()} onClick={() => void saveKnowledgeText()}>Save for review</Button>
        </details>
        <details><summary>Test knowledge retrieval</summary>
          <label>Question<input value={searchQuery} onChange={(event) => setSearchQuery(event.target.value)} /></label>
          <Button disabled={busy !== null || !searchQuery.trim()} onClick={() => void searchKnowledge()}>Search knowledge</Button>
          {searchResults.map((item) => <article key={item.id}><strong>{item.title}</strong><p>{item.content}</p><small>Similarity: {item.similarity.toFixed(2)}</small></article>)}
        </details>
        {knowledge.map((item) => <div key={item.id} className="agent-control-item">
          <strong>{item.title}</strong> · {label(item.state)}
          <p className="cell-meta">{item.source_path}</p>
          {item.review_metadata?.review_notes && <p><strong>Review needed:</strong> {item.review_metadata.review_notes}</p>}
          {!!item.review_metadata?.source_refs?.length && <details><summary>Source evidence</summary><ul>{item.review_metadata.source_refs.map((source, index) => <li key={index}>{/^https:\/\//.test(source.url) ? <a href={source.url} target="_blank" rel="noopener noreferrer">{source.title}</a> : source.title}</li>)}</ul></details>}
          <details><summary>Review document text</summary><pre className="agent-knowledge-text">{item.content}</pre></details>
          <div className="integration-actions">
            {item.state === "draft" && <>
              <Button disabled={busy !== null} onClick={() => void decideKnowledge(item.id, "approve")}>Approve knowledge</Button>
              <Button disabled={busy !== null} onClick={() => void decideKnowledge(item.id, "reject")}>Reject</Button>
            </>}
            {item.state === "approved" && <><Button disabled={busy !== null} onClick={() => void decideKnowledge(item.id, "index")}>Refresh embeddings</Button><Button disabled={busy !== null} onClick={() => void decideKnowledge(item.id, "retire")}>Retire</Button></>}
          </div>
        </div>)}
      </div>}
      {error && <p role="alert">{error}</p>}
    </>}
  </section>;
}

export function AgentControlCentre(props: Parameters<typeof AgentControlPanel>[0]) {
  return props.mode === "inbox" ? <WhatsAppInbox key={props.userId} {...props} /> : <AgentControlPanel {...props} />;
}
