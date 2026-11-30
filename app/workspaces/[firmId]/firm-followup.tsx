"use client";

import { useEffect, useState, type FormEvent } from "react";
import { Button } from "../../components/ui";

type EnquiryOption = { id: string; original_request: string; version: number; stage: string };
type Source = { id: string; title: string; version: number; reference: string };
type Draft = { id: string; body: string; decision: string; stale: boolean; expires_at: string };

export function FirmFollowup({ firmId, enquiries, canReview }: {
  firmId: string; enquiries: EnquiryOption[]; canReview: boolean;
}) {
  const root = "/api/firm-workspaces/" + encodeURIComponent(firmId);
  const base = root + "/follow-up-drafts";
  const [enabled, setEnabled] = useState<boolean | null>(null);
  const [selected, setSelected] = useState("");
  const [body, setBody] = useState("");
  const [query, setQuery] = useState("");
  const [sources, setSources] = useState<Source[]>([]);
  const [drafts, setDrafts] = useState<Draft[] | null>(null);
  const [offset, setOffset] = useState(0);
  const [question, setQuestion] = useState("");
  const [askAnswer, setAskAnswer] = useState<{
    answer: string;
    citations: { source_type: string; source_id: string; version: number }[];
    uncertainty: string;
    missing_data: string[];
    degraded_connectors: string[];
  } | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    const controller = new AbortController();
    void fetch(base + "?offset=" + offset, { cache: "no-store", signal: controller.signal }).then(async response => {
      if (!response.ok) throw new Error();
      const rows = await response.json();
      if (!controller.signal.aborted) setDrafts(rows);
    }).catch(() => {
      if (!controller.signal.aborted) setError("Unable to load follow-up drafts.");
    });
    return () => controller.abort();
  }, [base, offset]);

  useEffect(() => {
    const controller = new AbortController();
    void fetch(root + "/ai", { cache: "no-store", signal: controller.signal }).then(async response => {
      if (!response.ok) return;
      const data = await response.json();
      if (!controller.signal.aborted) setEnabled(data.enabled);
    }).catch(() => {});
    return () => controller.abort();
  }, [root]);

  async function assistant(action: "toggle" | "generate") {
    setError("");
    setBusy(true);
    try {
      const enquiry = enquiries.find(row => row.id === selected);
      if (action === "generate" && (!enquiry || query.trim().length < 2)) {
        throw new Error("Choose an enquiry and enter a guidance search.");
      }
      const response = await fetch(root + "/ai" + (action === "generate" ? "/follow-up" : ""), {
        method: action === "generate" ? "POST" : "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(action === "toggle" ? { enabled: !enabled } : {
          enquiry_id: enquiry?.id, enquiry_version: enquiry?.version, knowledge_query: query,
        }),
      });
      const data = await response.json();
      if (!response.ok) throw new Error(typeof data.detail === "string" ? data.detail : "Unable to use the firm assistant.");
      if (action === "toggle") setEnabled(data.enabled);
      else {
        setBody(data.body);
        setSources(data.sources);
      }
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Unable to use the firm assistant.");
    } finally {
      setBusy(false);
    }
  }

  async function save(path: string, method: "POST" | "PATCH", body: object) {
    setError("");
    setBusy(true);
    try {
      const response = await fetch(base + path, {
        method, headers: { "Content-Type": "application/json" }, body: JSON.stringify(body),
      });
      const data = await response.json();
      if (!response.ok) throw new Error(typeof data.detail === "string" ? data.detail : "Unable to save this draft.");
      if (method === "PATCH") setDrafts(rows => rows?.map(row => row.id === data.id ? data : row) ?? null);
      else if (offset === 0) setDrafts(rows => [data, ...(rows ?? [])].slice(0, 50));
      else setOffset(0);
      return true;
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Unable to save this draft.");
      return false;
    } finally {
      setBusy(false);
    }
  }

  async function askAssistant(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (question.trim().length < 2) return;
    setError("");
    setBusy(true);
    try {
      const response = await fetch(root + "/ai/ask", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ question }),
      });
      const data = await response.json().catch(() => null);
      if (!response.ok) throw new Error(typeof data?.detail === "string" ? data.detail : "AI unavailable; continue manually.");
      setAskAnswer(data);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "AI unavailable; continue manually.");
    } finally {
      setBusy(false);
    }
  }

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = event.currentTarget;
    const fields = new FormData(form);
    const enquiry = enquiries.find(row => row.id === fields.get("enquiry"));
    if (!enquiry) return;
    if (await save("", "POST", {
      enquiry_id: enquiry.id, enquiry_version: enquiry.version, body: fields.get("body"),
    })) {
      form.reset();
      setBody("");
      setSources([]);
      setSelected("");
    }
  }

  return <section className="space-y-4 rounded-lg border border-slate-200 bg-white p-5">
    <h2 className="text-lg font-semibold">Follow-up drafts</h2>
    <p>Review is recorded here. Sending is handled separately.</p>
    {error && <p role="alert">{error}</p>}
    {canReview && enabled !== null && <Button type="button" disabled={busy} onClick={() => void assistant("toggle")}>
      {enabled ? "Disable firm assistant" : "Enable firm assistant"}
    </Button>}
    {drafts?.length === 0 && <p>No drafts on this page.</p>}
    {drafts && <ul className="divide-y">{drafts.map(draft => <li className="space-y-2 py-3" key={draft.id}>
      <p className="whitespace-pre-wrap break-words">{draft.body}</p>
      <p className="capitalize">{draft.decision}{draft.stale && draft.decision !== "rejected" ? " · Out of date" : ""}</p>
      {canReview && draft.decision === "pending" && <div className="flex flex-wrap gap-2">
        <Button type="button" disabled={busy || draft.stale} onClick={() => void save("/" + draft.id + "/review", "PATCH", { decision: "approved" })}>Approve exact draft</Button>
        <Button type="button" disabled={busy} onClick={() => void save("/" + draft.id + "/review", "PATCH", { decision: "rejected" })}>Reject draft</Button>
      </div>}
    </li>)}</ul>}
    <div className="flex gap-2">
      {offset > 0 && <Button type="button" disabled={busy} onClick={() => setOffset(value => value - 50)}>Previous page</Button>}
      {drafts?.length === 50 && <Button type="button" disabled={busy} onClick={() => setOffset(value => value + 50)}>Next page</Button>}
    </div>
    <form className="space-y-2" onSubmit={event => void submit(event)}>
      <label className="field">Open enquiry<select name="enquiry" value={selected} disabled={busy} onChange={event => { setSelected(event.target.value); setSources([]); setBody(""); }} required>
        <option value="">Choose an enquiry from this queue</option>
        {enquiries.filter(enquiry => enquiry.stage !== "closed").map(enquiry =>
          <option value={enquiry.id} key={enquiry.id}>{enquiry.original_request.slice(0, 80)}</option>)}
      </select></label>
      {enabled && <>
        <label className="field">Search current approved guidance<input value={query} onChange={event => setQuery(event.target.value)} maxLength={120} /></label>
        <Button type="button" disabled={busy || !selected || query.trim().length < 2 || Boolean(body)}
          onClick={() => void assistant("generate")}>Generate suggestion</Button>
      </>}
      {sources.length > 0 && <div>
        <p>Review the suggestion against the guidance supplied to the assistant.</p>
        <ul className="list-disc pl-5">{sources.map(source => <li key={source.id}>{source.title}, {source.reference}, version {source.version}</li>)}</ul>
      </div>}
      <label className="field">Draft text<textarea name="body" value={body} onChange={event => setBody(event.target.value)}
        disabled={busy} rows={4} maxLength={12000} required /></label>
      <Button type="submit" disabled={busy}>Submit for review</Button>
    </form>
    {enabled && <div className="space-y-2 border-t pt-4">
      <h3 className="font-semibold">Ask firm assistant</h3>
      <form className="flex flex-wrap gap-2" onSubmit={event => void askAssistant(event)}>
        <input className="flex-1 rounded border px-2 py-1" aria-label="Ask about firm records" value={question} onChange={event => setQuestion(event.target.value)} maxLength={2000} placeholder="Ask a question about authorized firm records" required />
        <Button type="submit" disabled={busy}>Ask</Button>
      </form>
      {askAnswer && <div className="space-y-1 rounded border border-slate-200 p-3 text-sm">
        <p className="whitespace-pre-wrap">{askAnswer.answer}</p>
        <p className="text-xs text-slate-600">{askAnswer.uncertainty}</p>
        {askAnswer.missing_data.length > 0 && <p className="text-xs text-amber-700">{askAnswer.missing_data.join(" ")}</p>}
        {askAnswer.degraded_connectors.length > 0 && <p className="text-xs text-red-700">Degraded connectors: {askAnswer.degraded_connectors.join(", ")}</p>}
      </div>}
    </div>}
  </section>;
}
