"use client";

import { useEffect, useState } from "react";
import { request } from "../lib/crm";

interface Metrics {
  cohort: string;
  counts: Record<string, number>;
  rates: Record<string, number | null>;
}

const progress = [
  ["Contacted", "contact"],
  ["Qualified", "qualification"],
  ["Meeting booked", "booking"],
  ["Meeting held", "attendance"],
  ["Converted", "conversion"],
] as const;

export function IntakeMetrics({ userId, revision }: { userId: string; revision: number }) {
  const [live, setLive] = useState<Metrics | null>(null);
  const [synthetic, setSynthetic] = useState<Metrics | null>(null);
  const [error, setError] = useState(false);

  useEffect(() => {
    let active = true;
    Promise.all([
      request<Metrics>("/api/metrics/intake", userId),
      request<Metrics>("/api/metrics/intake?is_test=true", userId),
    ]).then(([actual, pilot]) => {
      if (active) { setLive(actual); setSynthetic(pilot); setError(false); }
    }).catch(() => { if (active) setError(true); });
    return () => { active = false; };
  }, [userId, revision]);

  return <section className="counsel-panel" aria-labelledby="intake-performance-title">
    <div className="operations-heading">
      <div>
        <h2 id="intake-performance-title">Intake performance</h2>
        <p>Live enquiries only. Test submissions are kept separate.</p>
      </div>
    </div>
    {error && <p role="alert">Intake figures are unavailable. Use Refresh to try again.</p>}
    {!error && (!live || !synthetic) && <p role="status">Loading intake figures…</p>}
    {!error && live && synthetic && <>
      {live.counts.total === 0 ? (
        <div className="operations-empty">
          <h3>No live enquiries yet</h3>
          <p>Performance figures will appear when live enquiries are recorded.</p>
        </div>
      ) : <>
        <div className="metrics operations-metrics" aria-label="Live intake totals">
          {[
            ["Total enquiries", live.counts.total],
            ["New", live.counts.new],
            ["Needs an owner", live.counts.unowned],
            ["Overdue follow-ups", live.counts.overdue],
          ].map(([name, value]) => <div className="metric" key={name}><span>{name}</span><strong>{value}</strong></div>)}
        </div>
        <details className="operations-details">
          <summary>View progress rates</summary>
          <dl className="operations-rate-list">
            {progress.map(([name, key]) => <div key={key}>
              <dt>{name}</dt>
              <dd>{live.rates[key] === null ? "Awaiting data" : `${Math.round(live.rates[key]! * 100)}%`}</dd>
            </div>)}
          </dl>
        </details>
      </>}
      <p className="operations-footnote">Pilot test enquiries: {synthetic.counts.total}. Excluded from live results.</p>
    </>}
  </section>;
}
