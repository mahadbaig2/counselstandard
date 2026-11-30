"use client";

import { useCallback, useEffect, useState } from "react";
import { Button } from "../../components/ui";

type Job = {
  id: string;
  kind: string;
  state: string;
  attempts: number;
  max_attempts: number;
  last_error: string | null;
  created_at: string;
};

type Prefs = {
  email_notifications: boolean;
  notification_email: string | null;
};

export function FirmOperations({ firmId }: { firmId: string }) {
  const base = `/api/firm-workspaces/${encodeURIComponent(firmId)}`;
  const [prefs, setPrefs] = useState<Prefs | null>(null);
  const [jobs, setJobs] = useState<Job[] | null>(null);
  const [stateFilter, setStateFilter] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  const load = useCallback(async (signal?: AbortSignal) => {
    setError("");
    const init: RequestInit = { cache: "no-store", signal };
    const [prefsRes, jobsRes] = await Promise.all([
      fetch(base + "/notifications/preferences", init),
      fetch(base + "/jobs" + (stateFilter ? `?state=${encodeURIComponent(stateFilter)}` : ""), init),
    ]);
    if (prefsRes.ok && !signal?.aborted) {
      setPrefs(await prefsRes.json());
    }
    if (jobsRes.ok && !signal?.aborted) {
      setJobs(await jobsRes.json());
    }
  }, [base, stateFilter]);

  useEffect(() => {
    const controller = new AbortController();
    void load(controller.signal).catch(() => {
      if (!controller.signal.aborted) setError("Unable to load operations status.");
    });
    return () => controller.abort();
  }, [load]);

  async function toggleEmailNotifications() {
    if (!prefs) return;
    setBusy(true);
    setError("");
    setNotice("");
    try {
      const response = await fetch(base + "/notifications/preferences", {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ email_notifications: !prefs.email_notifications }),
      });
      const data = await response.json().catch(() => null);
      if (!response.ok) throw new Error(typeof data?.detail === "string" ? data.detail : "Unable to update notification preference.");
      setPrefs(data);
      setNotice("Notification preference saved.");
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Unable to update notification preference.");
    } finally {
      setBusy(false);
    }
  }

  async function replayJob(jobId: string) {
    setBusy(true);
    setError("");
    setNotice("");
    try {
      const response = await fetch(base + "/jobs/" + encodeURIComponent(jobId) + "/replay", { method: "POST" });
      const data = await response.json().catch(() => null);
      if (!response.ok) throw new Error(typeof data?.detail === "string" ? data.detail : "Unable to replay job.");
      setJobs(rows => (rows ?? []).map(row => row.id === data.id ? data : row));
      setNotice("Job queued for retry.");
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Unable to replay job.");
    } finally {
      setBusy(false);
    }
  }

  return <section className="space-y-4 rounded-lg border border-slate-200 bg-white p-5">
    <h2 className="text-lg font-semibold">Notifications and job recovery</h2>
    {error && <p role="alert">{error}</p>}
    {notice && <p role="status">{notice}</p>}

    {prefs && <div className="flex flex-wrap items-center justify-between gap-2">
      <span>
        Email alerts ({prefs.notification_email ?? "no verified email"}): {prefs.email_notifications ? "Enabled" : "Disabled"}
      </span>
      <Button type="button" disabled={busy} onClick={() => void toggleEmailNotifications()}>
        {prefs.email_notifications ? "Disable email alerts" : "Enable email alerts"}
      </Button>
    </div>}

    {jobs !== null && <div className="space-y-3 border-t pt-3">
      <div className="flex flex-wrap items-end justify-between gap-2">
        <label className="field">Job state<select value={stateFilter} onChange={event => setStateFilter(event.target.value)}>
          <option value="">All states</option>
          <option value="pending">Pending</option>
          <option value="failed">Failed</option>
          <option value="dead">Dead</option>
          <option value="blocked">Blocked</option>
          <option value="unknown">Unknown</option>
          <option value="succeeded">Succeeded</option>
        </select></label>
        <Button type="button" disabled={busy} onClick={() => void load()}>Refresh jobs</Button>
      </div>
      {jobs.length === 0 ? <p>No background jobs in this view.</p> : <ul className="divide-y text-sm">
        {jobs.map(job => <li key={job.id} className="flex flex-wrap items-center justify-between gap-2 py-2">
          <div>
            <strong>{job.kind}</strong> · <span className="capitalize">{job.state}</span> ({job.attempts}/{job.max_attempts})
            {job.last_error && <p className="text-xs text-red-700">{job.last_error}</p>}
          </div>
          {(job.state === "failed" || job.state === "dead" || job.state === "blocked") && (
            <Button type="button" disabled={busy} onClick={() => void replayJob(job.id)}>Replay</Button>
          )}
        </li>)}
      </ul>}
    </div>}
  </section>;
}
