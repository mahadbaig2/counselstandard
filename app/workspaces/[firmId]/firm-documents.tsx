"use client";

import { useEffect, useState, type FormEvent } from "react";
import { Button } from "../../components/ui";

type Document = {
  id: string;
  filename: string;
  mime_type?: string;
  sha256: string;
  access_category: string;
  version?: number;
  scan_status?: string;
};
type RecordOption = { id: string; label: string };
type Records = Record<"contact" | "enquiry" | "matter", RecordOption[]>;

const MAX_BYTES = 10 * 1024 * 1024;

export function FirmDocuments({ firmId, records, canUpload, canRestrict }: {
  firmId: string; records: Records; canUpload: boolean; canRestrict: boolean;
}) {
  const base = "/api/firm-workspaces/" + encodeURIComponent(firmId) + "/documents";
  const [documents, setDocuments] = useState<Document[] | null>(null);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [busy, setBusy] = useState(false);
  const [link, setLink] = useState<keyof Records | "">("");
  const [offset, setOffset] = useState(0);

  useEffect(() => {
    const controller = new AbortController();
    void fetch(base + "?offset=" + offset, { cache: "no-store", signal: controller.signal }).then(async response => {
      if (!response.ok) throw new Error();
      const rows = await response.json();
      if (!controller.signal.aborted) setDocuments(rows);
    }).catch(() => {
      if (!controller.signal.aborted) setError("Unable to load documents.");
    });
    return () => controller.abort();
  }, [base, offset]);

  async function upload(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = event.currentTarget;
    const fields = new FormData(form);
    const file = fields.get("original");
    setError("");
    setNotice("");
    if (!(file instanceof File) || !file.size || file.size > MAX_BYTES) {
      setError("Choose a non-empty file (.txt, .pdf, .docx, .png, .jpeg) up to 10 MB.");
      return;
    }
    setBusy(true);
    try {
      const bytes = new Uint8Array(await file.arrayBuffer());
      let binary = "";
      for (let i = 0; i < bytes.length; i++) binary += String.fromCharCode(bytes[i]);
      const original = btoa(binary);
      const response = await fetch(base, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          filename: file.name,
          original_base64: original,
          access_category: fields.get("access_category") ?? "firm",
          record_type: link || null,
          record_id: fields.get("record_id"),
        }),
      });
      const data = await response.json();
      if (!response.ok) throw new Error(typeof data.detail === "string" ? data.detail : "Check the file and its record link.");
      if (offset === 0) setDocuments(rows => [data, ...(rows ?? [])].slice(0, 50));
      else setOffset(0);
      form.reset();
      setLink("");
      setNotice("Original uploaded.");
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Unable to upload the document.");
    } finally {
      setBusy(false);
    }
  }

  return <section className="space-y-4 rounded-lg border border-slate-200 bg-white p-5">
    <h2 className="text-lg font-semibold">Documents</h2>
    {error && <p role="alert">{error}</p>}
    {notice && <p role="status">{notice}</p>}
    {documents?.length === 0 && <p>No documents on this page.</p>}
    {documents && <ul className="divide-y">{documents.map(document => <li className="py-2" key={document.id}>
      <a className="font-medium underline" href={base + "/" + document.id + "/original"} download>{document.filename}</a>
      <p className="text-sm text-slate-600">
        {document.access_category === "owner" ? "Owners only" : "Firm members"}
        {document.version ? ` · v${document.version}` : ""}
        {document.scan_status ? ` · Scan: ${document.scan_status}` : ""}
      </p>
    </li>)}</ul>}
    <div className="flex gap-3">
      {offset > 0 && <Button type="button" onClick={() => setOffset(value => value - 50)}>Previous page</Button>}
      {documents?.length === 50 && <Button type="button" onClick={() => setOffset(value => value + 50)}>Next page</Button>}
    </div>
    {canUpload && <form className="space-y-2" onSubmit={event => void upload(event)}>
      <label className="field">Document file (.txt, .pdf, .docx, .png, .jpeg)<input type="file" name="original" accept=".txt,.pdf,.docx,.png,.jpg,.jpeg" required /></label>
      {canRestrict && <label className="field">Access<select name="access_category">
        <option value="firm">Firm members</option><option value="owner">Owners only</option>
      </select></label>}
      <label className="field">Link to<select value={link} onChange={event => setLink(event.target.value as keyof Records | "")}>
        <option value="">Firm only</option><option value="contact">Contact</option>
        <option value="enquiry">Enquiry</option><option value="matter">Matter</option>
      </select></label>
      {link && <label className="field">Record<select name="record_id" key={link} required>
        <option value="">Choose a record</option>
        {records[link].map(record => <option key={record.id} value={record.id}>{record.label}</option>)}
      </select></label>}
      <Button type="submit" disabled={busy}>Upload original</Button>
    </form>}
  </section>;
}
