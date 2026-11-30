"use client";

import { useEffect, useState, type FormEvent } from "react";
import { Button } from "../../components/ui";

type EnquiryOption = { id: string; original_request: string; version: number; stage: string };
type Draft = { id: string; body: string; decision: string; stale: boolean; expires_at: string };

export function FirmFollowup({ firmId, enquiries, canReview }: {
  firmId: string; enquiries: EnquiryOption[]; canReview: boolean;
}) {
  const base = "/api/firm-workspaces/" + encodeURIComponent(firmId) + "/follow-up-drafts";
  const [drafts, setDrafts] = useState<Draft[] | null>(null);
  const [offset, setOffset] = useState(0);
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

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = event.currentTarget;
    const fields = new FormData(form);
    const enquiry = enquiries.find(row => row.id === fields.get("enquiry"));
    if (!enquiry) return;
    if (await save("", "POST", {
      enquiry_id: enquiry.id, enquiry_version: enquiry.version, body: fields.get("body"),
    })) form.reset();
  }

  return <section className="space-y-4 rounded-lg border border-slate-200 bg-white p-5">
    <h2 className="text-lg font-semibold">Follow-up drafts</h2>
    <p>Review is recorded here. Sending is handled separately.</p>
    {error && <p role="alert">{error}</p>}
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
      <label className="field">Open enquiry<select name="enquiry" required>
        <option value="">Choose an enquiry from this queue</option>
        {enquiries.filter(enquiry => enquiry.stage !== "closed").map(enquiry =>
          <option value={enquiry.id} key={enquiry.id}>{enquiry.original_request.slice(0, 80)}</option>)}
      </select></label>
      <label className="field">Draft text<textarea name="body" rows={4} maxLength={12000} required /></label>
      <Button type="submit" disabled={busy}>Submit for review</Button>
    </form>
  </section>;
}
