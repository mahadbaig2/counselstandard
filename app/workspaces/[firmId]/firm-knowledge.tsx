"use client";

import { useEffect, useState, type FormEvent } from "react";
import { Button } from "../../components/ui";

type Entry = {
  id: string; title: string; category: string; source_reference: string; body: string;
  version: number; state: string; effective_on: string | null; review_due_on: string | null; needs_review: boolean;
};

const categories = { policy: "Policy", service: "Service description", response_template: "Response template" };

export function FirmKnowledge({ firmId }: { firmId: string }) {
  const base = "/api/firm-workspaces/" + encodeURIComponent(firmId);
  const [entries, setEntries] = useState<Entry[]>([]);
  const [canManage, setCanManage] = useState(false);
  const [revision, setRevision] = useState<Entry | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [offset, setOffset] = useState(0);
  const [query, setQuery] = useState("");
  const [loading, setLoading] = useState(true);

  const listUrl = base + "/knowledge?" + new URLSearchParams({ offset: String(offset), query });

  useEffect(() => {
    const controller = new AbortController();
    const init = { cache: "no-store", signal: controller.signal } as const;
    void Promise.all([fetch(listUrl, init), fetch(base + "/capabilities", init)])
      .then(async ([list, permissions]) => {
        if (!list.ok || !permissions.ok) throw new Error();
        const [rows, grants] = await Promise.all([list.json(), permissions.json()]);
        if (controller.signal.aborted) return;
        setEntries(rows);
        setCanManage(grants.includes("firm:settings:write"));
        setLoading(false);
      }).catch(() => {
        if (controller.signal.aborted) return;
        setError("Unable to load firm knowledge.");
        setLoading(false);
      });
    return () => controller.abort();
  }, [base, listUrl]);

  async function save(event: FormEvent<HTMLFormElement>, entry?: Entry) {
    event.preventDefault();
    const form = event.currentTarget;
    const fields = Object.fromEntries(new FormData(form));
    setBusy(true);
    setError("");
    try {
      const response = await fetch(base + "/knowledge" + (entry ? "/" + entry.id + "/approve" : ""), {
        method: entry ? "PATCH" : "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(entry || !revision ? fields : { ...fields, supersedes_id: revision.id }),
      });
      const saved = await response.json() as Entry & { detail?: unknown };
      if (!response.ok) throw new Error(typeof saved.detail === "string" ? saved.detail : "Check the fields and try again.");
      const rows = await fetch(listUrl, { cache: "no-store" });
      if (!rows.ok) throw new Error("Saved. Refresh to see the latest knowledge entries.");
      setEntries(await rows.json());
      if (!entry) {
        form.reset();
        setRevision(null);
      }
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Unable to save this entry.");
    } finally {
      setBusy(false);
    }
  }

  function page(next: number) {
    setError("");
    setLoading(true);
    setOffset(next);
  }

  function search(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const next = String(new FormData(event.currentTarget).get("query") ?? "").trim();
    if (query === next && offset === 0) return;
    setQuery(next);
    page(0);
  }

  return <section className="space-y-4 rounded-lg border border-slate-200 bg-white p-5">
    <h2 className="text-lg font-semibold">Firm knowledge</h2>
    <form className="space-y-2" onSubmit={search}>
      <label className="field">Search approved knowledge<input name="query" type="search" maxLength={120} /></label>
      <div className="flex flex-wrap gap-2">
        <Button type="submit" disabled={loading || busy}>Search</Button>
        {query && <Button type="reset" disabled={loading || busy} onClick={() => { setQuery(""); page(0); }}>Clear search</Button>}
      </div>
    </form>
    {query && <p role="status">Approved entries matching {query}</p>}
    {error && <p role="alert">{error}</p>}
    {loading && <p role="status">Loading knowledge entries</p>}
    {!loading && !entries.length && <p>No knowledge entries on this page.</p>}
    {!loading && <ul className="divide-y">{entries.map(entry => <li className="py-3" key={entry.id}>
      <details>
        <summary className="cursor-pointer font-medium">{entry.title} · Version {entry.version} · {entry.state}</summary>
        <p className="mt-2">Source {entry.source_reference}</p>
        {entry.effective_on && <p>Effective {entry.effective_on} · Review due {entry.review_due_on}</p>}
        {entry.needs_review && <p className="font-semibold">Review overdue</p>}
        <p className="my-2 whitespace-pre-wrap break-words">{entry.body}</p>
        {canManage && entry.state === "draft" && <form className="space-y-2" onSubmit={event => void save(event, entry)}>
          <label className="field">Effective date<input type="date" name="effective_on" required /></label>
          <label className="field">Review due date<input type="date" name="review_due_on" required /></label>
          <Button type="submit" disabled={busy}>Approve this version</Button>
        </form>}
        {canManage && entry.state === "approved" && <Button type="button" onClick={() => setRevision(entry)}>Draft a revision</Button>}
      </details>
    </li>)}</ul>}
    <div className="flex gap-3">
      {offset > 0 && <Button type="button" disabled={loading || busy} onClick={() => page(offset - 25)}>Previous page</Button>}
      {entries.length === 25 && <Button type="button" disabled={loading || busy} onClick={() => page(offset + 25)}>Next page</Button>}
    </div>
    {canManage && <form key={revision?.id ?? "new"} className="space-y-2" onSubmit={event => void save(event)}>
      <h3 className="font-semibold">{revision ? "Revise " + revision.title : "Draft a knowledge entry"}</h3>
      <label className="field">Title<input name="title" defaultValue={revision?.title} maxLength={255} required /></label>
      <label className="field">Category<select name="category" defaultValue={revision?.category ?? "policy"}>
        {Object.entries(categories).map(([value, label]) => <option key={value} value={value}>{label}</option>)}
      </select></label>
      <label className="field">Source reference<input name="source_reference" defaultValue={revision?.source_reference} maxLength={255} required /></label>
      <label className="field">Text<textarea name="body" defaultValue={revision?.body} maxLength={20000} rows={5} required /></label>
      <Button type="submit" disabled={busy}>Save draft</Button>
      {revision && <Button type="button" disabled={busy} onClick={() => setRevision(null)}>Cancel revision</Button>}
    </form>}
  </section>;
}
