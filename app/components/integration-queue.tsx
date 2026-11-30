"use client";

import { useEffect, useState } from "react";
import { Button } from "./ui";
import { label, request } from "../lib/crm";

interface QueueItem {
  id: string;
  provider: string;
  operation?: string;
  resource_id?: string;
  enquiry_id?: string;
  state: string;
  attempts: number;
  last_error: string | null;
}
interface Queue { events: QueueItem[]; jobs: QueueItem[] }
type ListedItem = QueueItem & { kind: "event" | "job" };

function groupItems(items: ListedItem[]) {
  const groups = new Map<string, ListedItem[]>();
  for (const item of items) {
    const key = [item.kind, item.provider, item.resource_id || item.enquiry_id || item.id,
      item.operation || "", item.state, item.last_error || ""].join(":");
    groups.set(key, [...(groups.get(key) || []), item]);
  }
  return [...groups.values()];
}

export function IntegrationQueue({ userId, revision }: { userId: string; revision: number }) {
  const [queue, setQueue] = useState<Queue | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState<string | null>(null);
  const [refresh, setRefresh] = useState(0);
  useEffect(() => {
    let active = true;
    request<Queue>("/api/integrations/queue", userId)
      .then((result) => { if (active) { setQueue(result); setError(""); } })
      .catch(() => { if (active) setError("Integration items could not be loaded. Use Refresh to try again."); });
    return () => { active = false; };
  }, [userId, revision, refresh]);

  async function retry(kind: "event" | "job", item: QueueItem) {
    setBusy(item.id); setError("");
    try {
      await request(`/api/integrations/retry/${kind}/${item.id}`, userId, { method: "POST" });
      setRefresh((value) => value + 1);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Retry could not be queued.");
    } finally { setBusy(null); }
  }

  const items = queue ? [
    ...queue.events.map((item) => ({ ...item, kind: "event" as const })),
    ...queue.jobs.map((item) => ({ ...item, kind: "job" as const })),
  ] : [];
  const excluded = items.filter((item) => item.state === "review" &&
    item.last_error?.startsWith("Task is not a verified synthetic"));
  const attention = items.filter((item) => !excluded.includes(item));
  const groups = groupItems(attention);
  const excludedGroups = groupItems(excluded);

  return <section className="counsel-panel" aria-labelledby="integration-attention-title">
    <div className="operations-heading">
      <div>
        <h2 id="integration-attention-title">Integration attention</h2>
        <p>Items that need a person to check the source or fix a failed connection.</p>
      </div>
      {queue && <span className="operations-count">{groups.length} needing action</span>}
    </div>
    {!queue && !error && <p role="status">Loading integration items…</p>}
    {queue && groups.length === 0 && <div className="operations-empty">
      <h3>No integration problems need attention</h3>
      <p>New issues will appear here.</p>
    </div>}
    {groups.map((group) => {
      const item = group[0];
      return <div key={`${item.kind}:${item.id}`} className="integration-item">
        <div>
          <strong>{label(item.provider)} {item.operation ? label(item.operation) : "item"}</strong>
          <span className="cell-meta">{item.resource_id || item.enquiry_id || item.id}{group.length > 1 ? ` · ${group.length} related events` : ""}</span>
        </div>
        <p>{item.last_error || "The connection needs review."}</p>
        {item.state === "review" ? <p className="integration-guidance">Check and resolve the source before retrying.</p> :
          <div className="integration-actions">
            {group.map((entry) => <Button key={entry.id} disabled={busy !== null}
              onClick={() => retry(entry.kind, entry)}>
              {busy === entry.id ? "Queuing…" : "Retry failed item"}
            </Button>)}
          </div>}
      </div>;
    })}
    {queue && excludedGroups.length > 0 && <details className="operations-details excluded-items">
      <summary>{excludedGroups.length} excluded pilot task{excludedGroups.length === 1 ? "" : "s"}</summary>
      <p>These Asana tasks did not come from the approved test forms. They were kept out of the CRM; retrying them would not make them valid.</p>
      <ul>{excludedGroups.map((group) => <li key={group[0].id}>
        Task {group[0].resource_id || group[0].id}{group.length > 1 ? ` · ${group.length} events` : ""}
      </li>)}</ul>
    </details>}
    {error && <p role="alert">{error}</p>}
  </section>;
}
