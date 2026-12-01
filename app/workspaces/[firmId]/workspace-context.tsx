"use client";

import { createContext, useCallback, useContext, useEffect, useState, type ReactNode } from "react";

export type FirmSummary = {
  organization_id: string;
  name: string;
  jurisdiction: string | null;
  country?: string | null;
  timezone: string;
  locale: string;
  currency: string | null;
};

export type OverviewMetrics = {
  enquiries_by_stage: Record<string, number>;
  new_website_enquiries: number;
  unassigned_enquiries: number;
  overdue_enquiries: number;
  matters_by_status: Record<string, number>;
  median_first_response_seconds?: number | null;
  unanswered_conversations?: number;
  provider_health?: Record<string, { status: string; last_error?: string | null }>;
  job_backlog?: Record<string, number>;
  generated_at: string;
};

type WorkspaceContextValue = {
  firmId: string;
  firm: FirmSummary | null;
  firms: FirmSummary[];
  overview: OverviewMetrics | null;
  loading: boolean;
  error: string;
  assistantOpen: boolean;
  setAssistantOpen: (open: boolean | ((prev: boolean) => boolean)) => void;
  setFirm: (firm: FirmSummary) => void;
  refreshOverview: () => Promise<void>;
};

const WorkspaceContext = createContext<WorkspaceContextValue | null>(null);

export function WorkspaceProvider({ firmId, children }: { firmId: string; children: ReactNode }) {
  const [firm, setFirm] = useState<FirmSummary | null>(null);
  const [firms, setFirms] = useState<FirmSummary[]>([]);
  const [overview, setOverview] = useState<OverviewMetrics | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [assistantOpen, setAssistantOpen] = useState(false);

  const refreshOverview = useCallback(async (signal?: AbortSignal) => {
    try {
      const res = await fetch(`/api/firm-workspaces/${encodeURIComponent(firmId)}/overview`, {
        cache: "no-store",
        signal,
      });
      if (res.ok) setOverview(await res.json());
    } catch {
      // Non-blocking metrics refresh
    }
  }, [firmId]);

  useEffect(() => {
    // Clear previous firm's state immediately on firm switch
    setFirm(null);
    setOverview(null);
    setError("");
    setLoading(true);
    setAssistantOpen(false);

    const controller = new AbortController();
    Promise.all([
      fetch(`/api/firm-workspaces/${encodeURIComponent(firmId)}`, { cache: "no-store", signal: controller.signal }),
      fetch("/api/firm-workspaces", { cache: "no-store", signal: controller.signal }),
    ])
      .then(async ([firmRes, listRes]) => {
        if (!firmRes.ok) {
          throw new Error(firmRes.status === 404 ? "Firm workspace not found." : "Unable to load this firm workspace.");
        }
        const firmData: FirmSummary = await firmRes.json();
        const firmsData: FirmSummary[] = listRes.ok ? await listRes.json() : [firmData];
        if (!controller.signal.aborted) {
          setFirm(firmData);
          setFirms(firmsData);
          setLoading(false);
        }
        void refreshOverview(controller.signal);
      })
      .catch((cause) => {
        if (!controller.signal.aborted) {
          setError(cause instanceof Error ? cause.message : "Unable to load this firm workspace.");
          setLoading(false);
        }
      });
    return () => controller.abort();
  }, [firmId, refreshOverview]);

  return (
    <WorkspaceContext.Provider
      value={{
        firmId,
        firm,
        firms,
        overview,
        loading,
        error,
        assistantOpen,
        setAssistantOpen,
        setFirm,
        refreshOverview,
      }}
    >
      {children}
    </WorkspaceContext.Provider>
  );
}

export function useWorkspace() {
  const ctx = useContext(WorkspaceContext);
  if (!ctx) throw new Error("useWorkspace must be used inside WorkspaceProvider");
  return ctx;
}
