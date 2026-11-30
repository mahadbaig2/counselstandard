"use client";

import { useCallback, useEffect, useState, type FormEvent } from "react";
import { Button } from "../../components/ui";

type ExportMeta = { id: string; status: string; created_at: string; expires_at: string; expired: boolean };
type DryRunRow = {
  row_index: number;
  status: "new" | "duplicate_candidate" | "invalid";
  reasons: string[];
  duplicate_contact_ids: string[];
  full_name: string;
  email: string | null;
  phone: string | null;
  organisation: string | null;
};

export function FirmDataOps({ firmId, canWrite, isOwner }: {
  firmId: string;
  canWrite: boolean;
  isOwner: boolean;
}) {
  const base = `/api/firm-workspaces/${encodeURIComponent(firmId)}`;
  const [exportsList, setExportsList] = useState<ExportMeta[]>([]);
  const [csvText, setCsvText] = useState("");
  const [previewRows, setPreviewRows] = useState<DryRunRow[] | null>(null);
  const [selectedRows, setSelectedRows] = useState<number[]>([]);
  const [closureStatus, setClosureStatus] = useState<string>("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  const load = useCallback(async () => {
    if (!canWrite) return;
    const response = await fetch(base + "/exports", { cache: "no-store" });
    if (response.ok) setExportsList(await response.json());
  }, [base, canWrite]);

  useEffect(() => {
    void load();
  }, [load]);

  if (!canWrite) return null;

  async function generateExport() {
    setBusy(true);
    setError("");
    setNotice("");
    try {
      const response = await fetch(base + "/exports", { method: "POST" });
      const data = await response.json().catch(() => null);
      if (!response.ok) throw new Error(typeof data?.detail === "string" ? data.detail : "Unable to create export.");
      await load();
      setNotice("Firm export ready for download.");
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Unable to create export.");
    } finally {
      setBusy(false);
    }
  }

  async function runDryRun(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setBusy(true);
    setError("");
    setNotice("");
    try {
      const response = await fetch(base + "/imports/contacts:dry-run", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ csv_text: csvText }),
      });
      const data = await response.json().catch(() => null);
      if (!response.ok) throw new Error(typeof data?.detail === "string" ? data.detail : "Unable to validate CSV.");
      const rows = (data.rows ?? []) as DryRunRow[];
      setPreviewRows(rows);
      setSelectedRows(rows.filter(r => r.status === "new").map(r => r.row_index));
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Unable to validate CSV.");
    } finally {
      setBusy(false);
    }
  }

  async function commitImport() {
    setBusy(true);
    setError("");
    setNotice("");
    try {
      const response = await fetch(base + "/imports/contacts:commit", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ csv_text: csvText, confirmed_rows: selectedRows }),
      });
      const data = await response.json().catch(() => null);
      if (!response.ok) throw new Error(typeof data?.detail === "string" ? data.detail : "Unable to import contacts.");
      setNotice(`Imported ${data.inserted_count} contacts (${data.skipped_count} skipped, ${data.failed_rows.length} failed).`);
      setPreviewRows(null);
      setCsvText("");
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Unable to import contacts.");
    } finally {
      setBusy(false);
    }
  }

  async function requestClosure(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!window.confirm("Record a workspace closure request? Data is retained pending operator review.")) return;
    const reason = String(new FormData(event.currentTarget).get("reason") ?? "");
    setBusy(true);
    setError("");
    try {
      const response = await fetch(base + "/closure-request", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ reason: reason || null }),
      });
      const data = await response.json().catch(() => null);
      if (!response.ok) throw new Error(typeof data?.detail === "string" ? data.detail : "Unable to record closure request.");
      setClosureStatus(`Closure request recorded (${data.status}).`);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Unable to record closure request.");
    } finally {
      setBusy(false);
    }
  }

  return <div className="space-y-4 border-t pt-4">
    <h3 className="font-semibold">Data export, contact import, and workspace closure</h3>
    {error && <p role="alert">{error}</p>}
    {notice && <p role="status">{notice}</p>}

    <div className="space-y-2">
      <Button type="button" disabled={busy} onClick={() => void generateExport()}>Generate firm JSON export</Button>
      {exportsList.length > 0 && <ul className="divide-y text-sm">
        {exportsList.map(item => <li key={item.id} className="flex items-center justify-between py-1">
          <span>Export {item.id.slice(0, 8)} · {new Date(item.created_at).toLocaleString()}</span>
          {!item.expired
            ? <a className="underline" href={`${base}/exports/${encodeURIComponent(item.id)}`} download>Download JSON</a>
            : <span>Expired</span>}
        </li>)}
      </ul>}
    </div>

    <form className="space-y-2" onSubmit={event => void runDryRun(event)}>
      <label className="field">Import contacts CSV (columns: full_name,email,phone,organisation)
        <textarea value={csvText} onChange={event => setCsvText(event.target.value)} rows={4} placeholder="full_name,email,phone,organisation" required />
      </label>
      <Button type="submit" disabled={busy}>Preview CSV import</Button>
    </form>

    {previewRows && <div className="space-y-2 text-sm">
      <ul className="divide-y">
        {previewRows.map(row => <li key={row.row_index} className="flex items-center justify-between gap-2 py-1">
          <label className="flex items-center gap-2">
            <input
              type="checkbox"
              disabled={row.status === "invalid"}
              checked={selectedRows.includes(row.row_index)}
              onChange={event => {
                setSelectedRows(current => event.target.checked
                  ? [...current, row.row_index]
                  : current.filter(i => i !== row.row_index));
              }}
            />
            <span>Row {row.row_index + 1}: {row.full_name || "(missing name)"} · {row.status}</span>
          </label>
          {row.reasons.length > 0 && <span className="text-xs text-slate-600">{row.reasons.join("; ")}</span>}
        </li>)}
      </ul>
      <Button type="button" disabled={busy || selectedRows.length === 0} onClick={() => void commitImport()}>
        Confirm import ({selectedRows.length} rows)
      </Button>
    </div>}

    {isOwner && <form className="space-y-2 border-t pt-3" onSubmit={event => void requestClosure(event)}>
      <label className="field">Request workspace closure (reason)<input name="reason" maxLength={2000} /></label>
      <Button type="submit" disabled={busy}>Submit closure request</Button>
      {closureStatus && <p role="status">{closureStatus}</p>}
    </form>}
  </div>;
}
