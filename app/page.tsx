"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import Link from "next/link";
import { ConnectionGuides } from "./components/connection-guides";
import { AgentControlCentre } from "./components/agent-control-centre";
import { EnquiryWorkflow } from "./components/enquiry-workflow";
import { EnquiryConversation } from "./components/enquiry-conversation";
import { IntakeMetrics } from "./components/intake-metrics";
import { IntegrationQueue } from "./components/integration-queue";
import { ManagementDashboard } from "./components/management-dashboard";
import { StaffGate, useStaff } from "./components/staff-gate";
import {
  Badge,
  Button,
  EmptyState,
  Icon,
  type IconName,
} from "./components/ui";
import {
  dateTime,
  initials,
  label,
  request,
  stages,
  surfaceLabel,
  type AuditEvent,
  type Contact,
  type Enquiry,
  type Health,
  type Service,
  type StaffUser,
  type UserContext,
} from "./lib/crm";

type View = "dashboard" | "inbox" | "intake" | "contacts" | "operations" | "whatsapp" | "connections";
const views: { id: View; title: string; icon: IconName }[] = [
  { id: "dashboard", title: "Dashboard", icon: "inbox" },
  { id: "inbox", title: "Intake queue", icon: "inbox" },
  { id: "whatsapp", title: "WhatsApp inbox", icon: "link" },
  { id: "contacts", title: "Contacts", icon: "contacts" },
  { id: "connections", title: "AI connections", icon: "link" },
];
const pageTitles: Record<View, string> = {
  dashboard: "Management dashboard",
  whatsapp: "WhatsApp inbox",
  inbox: "Unified intake queue",
  intake: "New enquiry",
  contacts: "Contacts",
  operations: "Agent control & operations",
  connections: "AI connections",
};
const descriptions: Record<View, string> = {
  dashboard: "A clear view of enquiries, staff actions and system health.",
  whatsapp: "Your conversations, automatic replies and staff handoffs in one place.",
  inbox: "Every enquiry, a clear owner and an accountable next step.",
  intake: "Capture the original request and give it a clear next action.",
  contacts: "The people and relationships behind your enquiries.",
  operations: "WhatsApp conversations and intake controls.",
  connections: "One record of work, across your workspace and AI assistants.",
};

export default function Page() {
  return (
    <StaffGate>
      <Dashboard />
    </StaffGate>
  );
}

function Dashboard() {
  const { profile, testMode } = useStaff();
  const [view, setView] = useState<View>("dashboard");
  const [menuOpen, setMenuOpen] = useState(false);
  const [health, setHealth] = useState<Health | null>(null);
  const [healthCheckedAt, setHealthCheckedAt] = useState<string | null>(null);
  const [healthError, setHealthError] = useState(false);
  const [users, setUsers] = useState<StaffUser[]>([]);
  const [userId, setUserId] = useState(profile.id);
  const [user, setUser] = useState<UserContext | null>(null);
  const [services, setServices] = useState<Service[]>([]);
  const [enquiries, setEnquiries] = useState<Enquiry[]>([]);
  const [contacts, setContacts] = useState<Contact[]>([]);
  const [selected, setSelected] = useState<Enquiry | null>(null);
  const [audit, setAudit] = useState<AuditEvent[]>([]);
  const [auditLoading, setAuditLoading] = useState(false);
  const [auditError, setAuditError] = useState(false);
  const [query, setQuery] = useState("");
  const [stage, setStage] = useState("");
  const [owner, setOwner] = useState("");
  const [contactQuery, setContactQuery] = useState("");
  const [loading, setLoading] = useState(true);
  const [loaded, setLoaded] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);
  const [revision, setRevision] = useState(0);
  const [page, setPage] = useState(0);
  const [nextAction, setNextAction] = useState("");
  const [nextActionDue, setNextActionDue] = useState("");
  const [newOwner, setNewOwner] = useState("");
  const intakeKey = useRef<string | null>(null);
  const formRef = useRef<HTMLFormElement>(null);
  const detailRef = useRef<HTMLElement>(null);
  const menuRef = useRef<HTMLDialogElement>(null);
  const rowFocus = useRef<HTMLButtonElement | null>(null);
  const selectedId = selected?.id;
  const canWrite = !!user?.permissions.includes("enquiries:write");
  const canAssign = !!user?.permissions.includes("enquiries:assign");
  const currentName =
    user?.name || users.find((u) => u.id === userId)?.name || "Workspace user";

  const checkHealth = useCallback(async () => {
    try {
      const result = await request<Health>("/health");
      setHealth(result);
      setHealthError(false);
    } catch {
      setHealth(null);
      setHealthError(true);
    }
    setHealthCheckedAt(new Date().toISOString());
  }, []);

  useEffect(() => {
    const initial = setTimeout(checkHealth, 0);
    const timer = setInterval(checkHealth, 60000);
    return () => {
      clearTimeout(initial);
      clearInterval(timer);
    };
  }, [checkHealth]);

  useEffect(() => {
    const controller = new AbortController();
    Promise.all([
      request<StaffUser[]>("/api/users", userId, { signal: controller.signal }),
      request<Service[]>("/api/services", userId, {
        signal: controller.signal,
      }),
    ])
      .then(([staff, catalogue]) => {
        setUsers(staff);
        setServices(catalogue);
      })
      .catch(() => {
        if (!controller.signal.aborted) {
          setError(
            "Staff or service options could not be loaded. Refresh to retry.",
          );
        }
      });
    request<UserContext>("/api/me", userId, { signal: controller.signal })
      .then(setUser)
      .catch(() => { if (!controller.signal.aborted) { setUser(null); setError("Your account could not be loaded. Refresh to retry."); } });
    return () => controller.abort();
  }, [userId, revision]);

  useEffect(() => {
    if (view !== "inbox" && view !== "contacts") return;
    const controller = new AbortController();
    const timer = setTimeout(async () => {
      setLoading(true);
      setLoaded(false);
      setError(null);
      try {
        if (view === "inbox") {
          const params = new URLSearchParams({ limit: "100" });
          if (query) params.set("search", query);
          if (stage) params.set("stage", stage);
          if (owner) params.set("owner_id", owner);
          const data = await request<Enquiry[]>(
            `/api/enquiries?${params}`,
            userId,
            { signal: controller.signal },
          );
          setEnquiries(data);
          setPage(0);
        } else {
          const params = new URLSearchParams({
            query: contactQuery,
            limit: "100",
          });
          setContacts(
            await request<Contact[]>(`/api/contacts?${params}`, userId, {
              signal: controller.signal,
            }),
          );
        }
        setLoaded(true);
      } catch (err) {
        if (!controller.signal.aborted)
          setError(
            err instanceof Error
              ? err.message
              : "Records could not be loaded. Please try again.",
          );
      } finally {
        if (!controller.signal.aborted) setLoading(false);
      }
    }, 200);
    return () => {
      clearTimeout(timer);
      controller.abort();
    };
  }, [view, query, stage, owner, contactQuery, userId, revision]);

  useEffect(() => {
    if (!selectedId) return;
    const controller = new AbortController();
    async function loadAudit() {
      setAuditLoading(true);
      setAuditError(false);
      try {
        setAudit(
          await request<AuditEvent[]>(
            `/api/enquiries/${selectedId}/audit`,
            userId,
            { signal: controller.signal },
          ),
        );
      } catch {
        if (!controller.signal.aborted) setAuditError(true);
      } finally {
        if (!controller.signal.aborted) setAuditLoading(false);
      }
    }
    void loadAudit();
    return () => controller.abort();
  }, [selectedId, userId, revision]);

  useEffect(() => {
    if (selectedId) detailRef.current?.focus();
  }, [selectedId]);

  useEffect(() => {
    if (menuOpen) menuRef.current?.showModal();
    else menuRef.current?.close();
  }, [menuOpen]);

  function navigate(next: View) {
    setView(next);
    setMenuOpen(false);
    setError(null);
    setSuccess(null);
  }
  function openRecord(record: Enquiry, origin?: HTMLButtonElement) {
    if (origin) rowFocus.current = origin;
    setSelected(record);
    setAudit([]);
    setNextAction(record.next_action || "");
    setNextActionDue(record.next_action_due ? new Date(new Date(record.next_action_due).getTime() -
      new Date(record.next_action_due).getTimezoneOffset() * 60000).toISOString().slice(0, 16) : "");
    setNewOwner(record.owner_id || "");
  }
  function closeRecord() {
    setSelected(null);
    rowFocus.current?.focus();
  }
  function changeUser(id: string) {
    setUserId(id);
    setUser(null);
    setSelected(null);
    setEnquiries([]);
    setContacts([]);
    setLoaded(false);
    setLoading(true);
    setSuccess(null);
    setError(null);
  }
  async function refreshRecord() {
    if (!selected) return;
    try {
      openRecord(
        await request<Enquiry>(`/api/enquiries/${selected.id}`, userId),
      );
      setRevision((r) => r + 1);
      setError(null);
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Record could not be refreshed.",
      );
    }
  }
  async function updateRecord(
    action: "stage" | "assign" | "next-action",
    data: Record<string, unknown>,
  ) {
    if (!selected || saving) return;
    setSaving(true);
    setError(null);
    setSuccess(null);
    try {
      const updated = await request<Enquiry>(
        `/api/enquiries/${selected.id}/${action}`,
        userId,
        {
          method: "PATCH",
          body: JSON.stringify({ ...data, expected_version: selected.version }),
        },
      );
      openRecord(updated);
      setRevision((r) => r + 1);
      setSuccess(`${updated.display_id} saved to CRM.`);
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Your change could not be saved.",
      );
    } finally {
      setSaving(false);
    }
  }
  async function createEnquiry(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (saving || !canWrite) return;
    const form = event.currentTarget;
    const values = Object.fromEntries(new FormData(form));
    intakeKey.current ||= crypto.randomUUID();
    setSaving(true);
    setError(null);
    setSuccess(null);
    try {
      const record = await request<Enquiry>("/api/enquiries", userId, {
        method: "POST",
        headers: { "Idempotency-Key": intakeKey.current },
        body: JSON.stringify({
          ...values,
          contact_phone: values.contact_phone || null,
          contact_email: values.contact_email || null,
        }),
      });
      intakeKey.current = null;
      form.reset();
      setView("inbox");
      setQuery("");
      setStage("");
      setOwner("");
      openRecord(record);
      setRevision((r) => r + 1);
      setSuccess(`${record.display_id} created and saved to CRM.`);
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "The enquiry could not be saved. Your input has been kept.",
      );
    } finally {
      setSaving(false);
    }
  }

  const navigation = (
    <>
      <Link className="wordmark" href="/" aria-label="SAK OS home">
        SAK OS<span>SAK Law Chamber</span>
      </Link>
      <div className="workspace-label">
        <span className="eyebrow">Operations & casework</span>
      </div>
      <nav aria-label="Main navigation">
        {views.filter((item) => item.id !== "connections").map((item) => (
          <button
            key={item.id}
            className={`nav-item ${view === item.id || (item.id === "inbox" && view === "intake") ? "active" : ""}`}
            aria-current={view === item.id ? "page" : undefined}
            onClick={() => navigate(item.id)}
          >
            <Icon name={item.icon} />
            {item.title}
          </button>
        ))}
        <span className="nav-heading">Practice governance</span>
        {user?.permissions.includes("enquiries:read") && (
          <button
            className={`nav-item ${view === "operations" ? "active" : ""}`}
            aria-current={view === "operations" ? "page" : undefined}
            onClick={() => navigate("operations")}
          >
            <Icon name="clock" />
            Agent control
          </button>
        )}
        <button
          className={`nav-item ${view === "connections" ? "active" : ""}`}
          aria-current={view === "connections" ? "page" : undefined}
          onClick={() => navigate("connections")}
        >
          <Icon name="link" />
          AI connections
        </button>
      </nav>
      <Link className="nav-item" href="/profile">
        <Icon name="contacts" />
        Staff & profile
      </Link>
      <div className="sidebar-foot">
        <div className="avatar">{initials(currentName)}</div>
        <div>
          <strong>{currentName}</strong>
          <span>
            {user
              ? label(user.role_id.replace(/^role-/, ""))
              : "Loading account…"}
          </span>
        </div>
      </div>
    </>
  );

  return (
    <div className="sak-app app-shell stitch-workspace">
      <a className="skip-link" href="#main-content">
        Skip to content
      </a>
      <aside className="sidebar">{navigation}</aside>
      <dialog
        ref={menuRef}
        className="mobile-navigation"
        onCancel={() => setMenuOpen(false)}
        onClose={() => setMenuOpen(false)}
      >
        <Button
          variant="quiet"
          className="menu-close"
          aria-label="Close navigation"
          onClick={() => setMenuOpen(false)}
        >
          <Icon name="close" />
        </Button>
        {navigation}
      </dialog>
      <div className="workspace">
        <header className="topbar">
          <div className="topbar-context">
            <Button
              className="mobile-menu"
              aria-label="Open navigation"
              aria-expanded={menuOpen}
              onClick={() => setMenuOpen(true)}
            >
              <Icon name="menu" />
            </Button>
            <span>
              Workspace <span className="breadcrumb-divider">/</span>{" "}
              <strong>{pageTitles[view]}</strong>
            </span>
          </div>
          <form className="workspace-search" onSubmit={(event) => { event.preventDefault(); navigate("inbox"); }}>
            <Icon name="search" /><input aria-label="Find an enquiry" placeholder="Search a contact, enquiry or request…" value={query} onChange={(event) => setQuery(event.target.value)} />
          </form>
          <div className="topbar-actions">
            <Badge
              tone={healthError ? "error" : health ? "success" : "neutral"}
            >
              {healthError
                ? "Service unavailable"
                : health
                  ? "Service reachable"
                  : "Checking service"}
            </Badge>
            <span className="avatar small" aria-label={currentName}>
              {initials(currentName)}
            </span>
          </div>
        </header>
        <main id="main-content" className="main-content">
          <div className="page-header">
            <div>
              <span className="eyebrow">SAK Law Chamber</span>
              <h1 className="sak-page-title">{pageTitles[view]}</h1>
              <p>{descriptions[view]}</p>
            </div>
            <div className="page-actions">
              {view !== "intake" && (
                <Button
                  aria-label="Refresh workspace"
                  onClick={() => {
                    setRevision((r) => r + 1);
                    void checkHealth();
                  }}
                >
                  <Icon name="refresh" />
                  <span>Refresh</span>
                </Button>
              )}
              {(view === "dashboard" || view === "inbox" || view === "contacts") && canWrite && (
                <Button variant="primary" onClick={() => navigate("intake")}>
                  <Icon name="plus" />
                  New enquiry
                </Button>
              )}
              {view === "intake" && (
                <Button onClick={() => navigate("inbox")}>
                  Back to enquiries
                </Button>
              )}
            </div>
          </div>
          {health && health.environment !== "production" && (
            <div className="pilot-notice">
              <Badge tone="warning">
                {label(health.environment)} workspace
              </Badge>
              <span>
                Fictional pilot records. Activity here is excluded from business
                conversion reporting.
              </span>
            </div>
          )}
          <div className="notifications" aria-live="polite" aria-atomic="true">
            {success && (
              <div className="notice notice-success">
                <Icon name="check" />
                <span>{success}</span>
                <Button
                  variant="quiet"
                  aria-label="Dismiss confirmation"
                  onClick={() => setSuccess(null)}
                >
                  <Icon name="close" />
                </Button>
              </div>
            )}
          </div>
          {error && (
            <div className="notice notice-error" role="alert">
              <span>{error}</span>
              <Button
                onClick={() =>
                  selected ? void refreshRecord() : setRevision((r) => r + 1)
                }
              >
                Refresh
              </Button>
            </div>
          )}
          {view === "dashboard" && user && <ManagementDashboard userId={userId} revision={revision} health={health}
            canViewMetrics={user.permissions.includes("metrics:read")} canApprove={user.permissions.includes("proposals:approve")}
            onQueue={() => navigate("inbox")} onAgents={() => navigate("operations")}
            onOpen={(enquiry) => { navigate("inbox"); openRecord(enquiry); }} />}
          {view === "whatsapp" && user && <AgentControlCentre mode="inbox" userId={userId} revision={revision}
            canApprove={user.permissions.includes("proposals:approve")} canViewMetrics={user.permissions.includes("metrics:read")} canAssign={canAssign} />}
          {view === "inbox" && (
            <>
              <div
                className="metrics"
                aria-label="Enquiries in the current view"
              >
                {[
                  {
                    title: "Enquiries in view",
                    count: enquiries.length,
                    note: "Up to 100 matching records",
                    icon: "inbox",
                  },
                  {
                    title: "New enquiries",
                    count: enquiries.filter((e) => e.stage === "new").length,
                    note: "Ready for initial review",
                    icon: "plus",
                  },
                  {
                    title: "Awaiting information",
                    count: enquiries.filter((e) => e.stage === "awaiting_info")
                      .length,
                    note: "Waiting for a next step",
                    icon: "clock",
                  },
                  {
                    title: "Needs an owner",
                    count: enquiries.filter((e) => !e.owner_id).length,
                    note: "Assignment required",
                    icon: "contacts",
                  },
                ].map((metric) => (
                  <div className="metric" key={metric.title}>
                    <div>
                      <span>{metric.title}</span>
                      <Icon name={metric.icon as IconName} />
                    </div>
                    <strong className="sak-numeric">
                      {loaded && !loading ? metric.count : "—"}
                    </strong>
                    <p>{metric.note}</p>
                  </div>
                ))}
              </div>
              <section
                className="table-panel"
                aria-labelledby="enquiry-list-title"
              >
                <div className="panel-heading">
                  <div>
                    <h2 id="enquiry-list-title">Enquiry inbox</h2>
                    <p>
                      Original requests, current progress and the next action.
                    </p>
                  </div>
                  {loaded && <Badge>{enquiries.length} in view</Badge>}
                </div>
                <div className="filter-bar">
                  <div className="search-field">
                    <Icon name="search" />
                    <input
                      aria-label="Search enquiries"
                      placeholder="Search name, reference or request…"
                      value={query}
                      onChange={(e) => setQuery(e.target.value)}
                    />
                  </div>
                  <select
                    aria-label="Filter by stage"
                    value={stage}
                    onChange={(e) => setStage(e.target.value)}
                  >
                    <option value="">All stages</option>
                    {stages.map((s) => (
                      <option key={s} value={s}>
                        {label(s)}
                      </option>
                    ))}
                  </select>
                  <select
                    aria-label="Filter by owner"
                    value={owner}
                    onChange={(e) => setOwner(e.target.value)}
                  >
                    <option value="">All owners</option>
                    {users.map((u) => (
                      <option key={u.id} value={u.id}>
                        {u.name}
                      </option>
                    ))}
                  </select>
                  {(query || stage || owner) && (
                    <Button
                      variant="quiet"
                      onClick={() => {
                        setQuery("");
                        setStage("");
                        setOwner("");
                      }}
                    >
                      Clear filters
                    </Button>
                  )}
                </div>
                <div
                  className="table-scroll"
                  tabIndex={0}
                  role="region"
                  aria-label="Enquiries table, scroll horizontally for more columns"
                  aria-busy={loading}
                >
                  <table>
                    <thead>
                      <tr>
                        <th scope="col">Reference & contact</th>
                        <th scope="col">Stage</th>
                        <th scope="col">Owner</th>
                        <th scope="col">Next action</th>
                        <th scope="col">Source</th>
                        <th scope="col">
                          <span className="sr-only">Open record</span>
                        </th>
                      </tr>
                    </thead>
                    <tbody>
                      {loading
                        ? Array.from({ length: 4 }, (_, i) => (
                            <tr key={i} aria-hidden="true">
                              <td colSpan={6}>
                                <div className="skeleton" />
                              </td>
                            </tr>
                          ))
                        : loaded &&
                          enquiries
                            .slice(page * 10, page * 10 + 10)
                            .map((e) => (
                              <tr
                                key={e.id}
                                className={
                                  selectedId === e.id ? "selected-row" : ""
                                }
                              >
                                <td>
                                  <button
                                    className="record-link"
                                    onClick={(event) =>
                                      openRecord(e, event.currentTarget)
                                    }
                                  >
                                    {e.display_id}
                                  </button>
                                  <strong className="cell-title">
                                    {e.contact_name}
                                  </strong>
                                  <span className="cell-meta">
                                    {e.service_name || "Service not specified"}
                                    {e.is_test ? " · Test record" : ""}
                                  </span>
                                </td>
                                <td>
                                  <Badge
                                    tone={
                                      e.stage === "awaiting_info"
                                        ? "warning"
                                        : e.stage === "new"
                                          ? "brand"
                                          : "neutral"
                                    }
                                  >
                                    {label(e.stage)}
                                  </Badge>
                                  {e.priority === "urgent" && (
                                    <span className="urgent-label">
                                      Urgent priority
                                    </span>
                                  )}
                                </td>
                                <td>
                                  <span className="owner-cell">
                                    {e.owner_name && (
                                      <span className="avatar tiny">
                                        {initials(e.owner_name)}
                                      </span>
                                    )}
                                    {e.owner_name || "Unassigned"}
                                  </span>
                                </td>
                                <td className="next-action-cell">
                                  {e.next_action || "Next action required"}
                                  {e.next_action_due && (
                                    <span className="cell-meta">
                                      Due {dateTime(e.next_action_due)} PKT
                                    </span>
                                  )}
                                </td>
                                <td>
                                  <span>{label(e.source_channel)}</span>
                                  <span className="cell-meta">
                                    Saved to CRM
                                  </span>
                                </td>
                                <td>
                                  <Button
                                    variant="quiet"
                                    aria-label={`Open ${e.display_id}`}
                                    onClick={(event) =>
                                      openRecord(e, event.currentTarget)
                                    }
                                  >
                                    <Icon name="arrow" />
                                  </Button>
                                </td>
                              </tr>
                            ))}
                    </tbody>
                  </table>
                </div>
                {!loading && !loaded && (
                  <EmptyState title="Enquiries unavailable">
                    We could not load this view. Use Refresh to try again.
                  </EmptyState>
                )}
                {!loading && loaded && enquiries.length === 0 && (
                  <EmptyState
                    title={
                      query || stage || owner
                        ? "No matching enquiries"
                        : "No enquiries yet"
                    }
                    action={
                      canWrite && (
                        <Button
                          variant="primary"
                          onClick={() => navigate("intake")}
                        >
                          <Icon name="plus" />
                          New enquiry
                        </Button>
                      )
                    }
                  >
                    {query || stage || owner
                      ? "Try another search or clear the filters."
                      : "Start with the original request and an accountable next action."}
                  </EmptyState>
                )}
                <div className="table-footer">
                  <span>
                    {loaded
                      ? `${enquiries.length ? page * 10 + 1 : 0}–${Math.min(page * 10 + 10, enquiries.length)} of ${enquiries.length} loaded records`
                      : "Records not loaded"}
                    <span className="scroll-hint">
                      {" "}
                      · Scroll for more columns
                    </span>
                  </span>
                  <div>
                    <Button
                      disabled={!loaded || page === 0}
                      onClick={() => setPage((p) => p - 1)}
                    >
                      Previous
                    </Button>
                    <Button
                      disabled={!loaded || (page + 1) * 10 >= enquiries.length}
                      onClick={() => setPage((p) => p + 1)}
                    >
                      Next
                    </Button>
                  </div>
                </div>
              </section>
              {selected && (
                <section
                  ref={detailRef}
                  tabIndex={-1}
                  className="record-detail"
                  aria-labelledby="record-title"
                  onKeyDown={(e) => {
                    if (e.key === "Escape") closeRecord();
                  }}
                >
                  <div className="detail-header">
                    <div>
                      <span className="eyebrow">
                        {selected.display_id} · Version {selected.version}
                      </span>
                      <h2 id="record-title">{selected.contact_name}</h2>
                      <p>
                        {selected.contact_phone || "Phone not recorded"} ·{" "}
                        {selected.contact_email || "Email not recorded"}
                      </p>
                    </div>
                    <div className="detail-header-actions">
                      <Button
                        aria-label="Refresh record"
                        onClick={refreshRecord}
                      >
                        <Icon name="refresh" />
                      </Button>
                      <Button aria-label="Close record" onClick={closeRecord}>
                        <Icon name="close" />
                      </Button>
                    </div>
                  </div>
                  <div className="detail-grid">
                    <div className="detail-main">
                      {["whatsapp", "website"].includes(selected.source_channel) && <EnquiryConversation key={selected.id} enquiryId={selected.id} userId={userId} canAssign={canAssign} canApprove={!!user?.permissions.includes("proposals:approve")} />}
                      <section className="sak-panel original-request">
                        <span className="eyebrow">Original request</span>
                        <p>{selected.original_request}</p>
                        <span className="cell-meta">
                          Captured {dateTime(selected.created_at)} ·
                          Asia/Karachi
                        </span>
                      </section>
                      <section className="sak-panel">
                        <h3>Enquiry information</h3>
                        <dl className="record-facts">
                          <div>
                            <dt>{selected.source_channel === "whatsapp" ? "Agreed service" : "Requested service"}</dt>
                            <dd>
                              {selected.service_name ||
                                selected.service_code ||
                                (selected.source_channel === "whatsapp" ? "Not yet agreed — see conversation progress" : "Not recorded")}
                            </dd>
                          </div>
                          <div>
                            <dt>Priority</dt>
                            <dd>{label(selected.priority)}</dd>
                          </div>
                          <div>
                            <dt>Source</dt>
                            <dd>{label(selected.source_channel)}</dd>
                          </div>
                          <div>
                            <dt>Owner</dt>
                            <dd>{selected.owner_name || "Unassigned"}</dd>
                          </div>
                        </dl>
                        {selected.extracted_summary && (
                          <div className="derived-facts">
                            <Badge tone="info">
                              Extracted summary · Requires review
                            </Badge>
                            <p style={{ whiteSpace: "pre-wrap" }}>{selected.extracted_summary}</p>
                          </div>
                        )}
                        {Object.keys(selected.confirmed_facts || {}).length >
                          0 && (
                          <div className="derived-facts">
                            <h3>Confirmed facts</h3>
                            <dl>
                              {Object.entries(selected.confirmed_facts).map(
                                ([key, value]) => (
                                  <div key={key}>
                                    <dt>{label(key)}</dt>
                                    <dd>
                                      {typeof value === "string"
                                        ? value
                                        : JSON.stringify(value)}
                                    </dd>
                                  </div>
                                ),
                              )}
                            </dl>
                          </div>
                        )}
                      </section>
                      <section className="sak-panel">
                        <div className="panel-heading compact">
                          <h3>Activity history</h3>
                          <span className="cell-meta">Asia/Karachi</span>
                        </div>
                        {auditLoading ? (
                          <p role="status">Loading activity…</p>
                        ) : auditError ? (
                          <p>
                            Activity could not be loaded. Refresh this record to
                            try again.
                          </p>
                        ) : audit.length === 0 ? (
                          <p>No activity has been recorded.</p>
                        ) : (
                          <ol className="timeline">
                            {audit.map((a) => (
                              <li key={a.id}>
                                <span className="timeline-mark">
                                  <Icon name="check" />
                                </span>
                                <div>
                                  <strong>{label(a.operation)}</strong>
                                  <span>
                                    {a.actor_name} ·{" "}
                                    {surfaceLabel(a.client_surface)}
                                  </span>
                                  <time dateTime={a.timestamp}>
                                    {dateTime(a.timestamp)} PKT
                                  </time>
                                </div>
                              </li>
                            ))}
                          </ol>
                        )}
                      </section>
                    </div>
                    <div className="detail-side">
                      <section className="sak-panel">
                        <h3>Next action</h3>
                        <label htmlFor="next-action">
                          Accountable next step
                        </label>
                        <textarea
                          id="next-action"
                          rows={3}
                          value={nextAction}
                          onChange={(e) => setNextAction(e.target.value)}
                          disabled={!canWrite || saving}
                        />
                        <label htmlFor="next-action-due">Due date and time</label>
                        <input id="next-action-due" type="datetime-local" value={nextActionDue}
                          onChange={(e) => setNextActionDue(e.target.value)} disabled={!canWrite || saving} />
                        <Button
                          variant="primary"
                          disabled={
                            !canWrite ||
                            saving ||
                            !nextAction.trim() ||
                            (nextAction === selected.next_action &&
                              (!nextActionDue || new Date(nextActionDue).getTime() ===
                                new Date(selected.next_action_due || "").getTime()))
                          }
                          onClick={() =>
                            updateRecord("next-action", {
                              next_action: nextAction,
                              next_action_due: nextActionDue ? new Date(nextActionDue).toISOString() : null,
                            })
                          }
                        >
                          {saving ? "Saving…" : "Save next action"}
                        </Button>
                      </section>
                      <section className="sak-panel">
                        <h3>Progress & ownership</h3>
                        <label htmlFor="record-owner">Assigned owner</label>
                        <select
                          id="record-owner"
                          value={newOwner}
                          onChange={(e) => setNewOwner(e.target.value)}
                          disabled={!canAssign || saving}
                        >
                          <option value="">Select owner</option>
                          {users.map((u) => (
                            <option key={u.id} value={u.id}>
                              {u.name}
                            </option>
                          ))}
                        </select>
                        <Button
                          disabled={
                            !canAssign ||
                            saving ||
                            !newOwner ||
                            newOwner === selected.owner_id
                          }
                          onClick={() =>
                            updateRecord("assign", { owner_id: newOwner })
                          }
                        >
                          Assign owner
                        </Button>
                        {(!canWrite || !canAssign) && (
                          <p className="permission-note">
                            Your account has limited access. Changes require the
                            appropriate permission.
                          </p>
                        )}
                      </section>
                      <EnquiryWorkflow
                        key={`${selected.id}:${selected.version}`}
                        enquiry={selected}
                        userId={userId}
                        canWrite={canWrite}
                        onUpdated={(record) => {
                          openRecord(record);
                          setRevision((r) => r + 1);
                          setSuccess(`${record.display_id} saved to CRM.`);
                        }}
                      />
                    </div>
                  </div>
                </section>
              )}
            </>
          )}
          {view === "intake" && (
            <div className="intake-layout">
              <form
                ref={formRef}
                onSubmit={createEnquiry}
                className="sak-panel intake-form"
                onChange={() => {
                  intakeKey.current = null;
                }}
              >
                <h2>Contact & request</h2>
                <p>
                  Keep the client’s own words separate from assessment or
                  advice.
                </p>
                <fieldset disabled={!canWrite || saving}>
                  <legend className="sr-only">Enquiry details</legend>
                  <div className="form-grid">
                    <div className="field">
                      <label htmlFor="contact-name">
                        Full name <span>(required)</span>
                      </label>
                      <input
                        id="contact-name"
                        name="contact_name"
                        autoComplete="name"
                        required
                        placeholder="e.g. Bilal Farooq"
                      />
                    </div>
                    <div className="field">
                      <label htmlFor="contact-phone">Phone</label>
                      <input
                        id="contact-phone"
                        name="contact_phone"
                        type="tel"
                        autoComplete="tel"
                        placeholder="e.g. +92 300 1234567"
                      />
                    </div>
                    <div className="field">
                      <label htmlFor="contact-email">Email</label>
                      <input
                        id="contact-email"
                        name="contact_email"
                        type="email"
                        autoComplete="email"
                        placeholder="e.g. client@example.com"
                      />
                    </div>
                    <div className="field">
                      <label htmlFor="service-code">
                        Requested service <span>(required)</span>
                      </label>
                      <select
                        id="service-code"
                        name="service_code"
                        required
                        defaultValue=""
                      >
                        {" "}
                        <option value="" disabled>
                          Select a service
                        </option>
                        {services.map((s) => (
                          <option key={s.id} value={s.code}>
                            {s.name}
                          </option>
                        ))}
                      </select>
                    </div>
                  </div>
                  <div className="field">
                    <label htmlFor="original-request">
                      Original client request <span>(required)</span>
                    </label>
                    <textarea
                      id="original-request"
                      name="original_request"
                      rows={5}
                      required
                      placeholder="Record the original statement, without rewriting its meaning."
                      aria-describedby="request-hint"
                    />
                    <span id="request-hint" className="field-hint">
                      This statement stays with the enquiry as its original
                      source.
                    </span>
                  </div>
                  <div className="form-grid">
                    <div className="field">
                      <label htmlFor="priority">Priority</label>
                      <select
                        id="priority"
                        name="priority"
                        defaultValue="medium"
                      >
                        {["low", "medium", "high", "urgent"].map((p) => (
                          <option key={p} value={p}>
                            {label(p)}
                          </option>
                        ))}
                      </select>
                    </div>
                    <div className="field">
                      <label htmlFor="intake-next-action">
                        Initial next action <span>(required)</span>
                      </label>
                      <input
                        id="intake-next-action"
                        name="next_action"
                        required
                        defaultValue="Review the request and follow up"
                      />
                    </div>
                  </div>
                  <div className="form-footer">
                    <span>Assigned to {currentName}</span>
                    <Button
                      variant="primary"
                      type="submit"
                      disabled={!canWrite || saving}
                    >
                      {saving ? "Saving enquiry…" : "Create enquiry"}
                      <Icon name="arrow" />
                    </Button>
                  </div>
                </fieldset>
                {!canWrite && (
                  <p className="permission-note">
                    Your account needs enquiry write permission to submit this
                    form.
                  </p>
                )}
              </form>
              <aside className="intake-aside">
                <Icon name="inbox" />
                <h3>A clear start to every enquiry</h3>
                <p>
                  Capture the request, preserve the source, and give the next
                  step an owner.
                </p>
                <ol>
                  <li>Record the client’s own words.</li>
                  <li>Choose the requested service.</li>
                  <li>Set the next accountable action.</li>
                </ol>
                <div className="notice notice-info">
                  A shared phone number may represent more than one person.
                  Check the contact association after saving.
                </div>
              </aside>
            </div>
          )}
          {view === "operations" && user?.permissions.includes("enquiries:read") && (
            <div className="operations-layout">
              <AgentControlCentre userId={userId} revision={revision} canApprove={user.permissions.includes("proposals:approve")}
                canViewMetrics={user.permissions.includes("metrics:read")} canAssign={canAssign} />
              {user.permissions.includes("metrics:read") && <>
                <IntakeMetrics userId={userId} revision={revision} />
                <IntegrationQueue userId={userId} revision={revision} />
              </>}
            </div>
          )}
          {view === "contacts" && (
            <section className="table-panel">
              <div className="panel-heading">
                <div>
                  <h2>Contact directory</h2>
                  <p>
                    Contact identity is separate from an instructed client
                    relationship.
                  </p>
                </div>
                <Badge>{loaded ? contacts.length : "—"} in view</Badge>
              </div>
              <div className="filter-bar">
                <div className="search-field">
                  <Icon name="search" />
                  <input
                    aria-label="Search contacts"
                    value={contactQuery}
                    onChange={(e) => setContactQuery(e.target.value)}
                    placeholder="Search name, phone, email or reference…"
                  />
                </div>
                {contactQuery && (
                  <Button variant="quiet" onClick={() => setContactQuery("")}>
                    Clear search
                  </Button>
                )}
              </div>
              <div
                className="table-scroll"
                tabIndex={0}
                role="region"
                aria-label="Contact directory, scroll horizontally for more columns"
                aria-busy={loading}
              >
                <table>
                  <thead>
                    <tr>
                      <th scope="col">Contact</th>
                      <th scope="col">Reference</th>
                      <th scope="col">Phone & email</th>
                      <th scope="col">Relationship</th>
                      <th scope="col">Language</th>
                    </tr>
                  </thead>
                  <tbody>
                    {loading ? (
                      <tr>
                        <td colSpan={5}>
                          <div className="skeleton" />
                        </td>
                      </tr>
                    ) : (
                      loaded &&
                      contacts.map((c) => (
                        <tr key={c.id}>
                          <td>
                            <span className="owner-cell">
                              <span className="avatar">
                                {initials(c.full_name)}
                              </span>
                              <strong>{c.full_name}</strong>
                            </span>
                          </td>
                          <td>
                            {c.display_id}
                            {c.is_test && (
                              <span className="cell-meta">Test record</span>
                            )}
                          </td>
                          <td>
                            {c.primary_phone || "Phone not recorded"}
                            <span className="cell-meta">
                              {c.primary_email || "Email not recorded"}
                            </span>
                          </td>
                          <td>
                            <Badge>{label(c.relationship_type)}</Badge>
                          </td>
                          <td>
                            {c.preferred_language === "en"
                              ? "English"
                              : c.preferred_language === "ur"
                                ? "Urdu"
                                : c.preferred_language}
                          </td>
                        </tr>
                      ))
                    )}
                  </tbody>
                </table>
              </div>
              {!loading && (
                <>
                  {!loaded ? (
                    <EmptyState title="Contacts unavailable">
                      Refresh to try loading the directory again.
                    </EmptyState>
                  ) : (
                    contacts.length === 0 && (
                      <EmptyState title="No contacts found">
                        Try another search, or create an enquiry to record a new
                        contact.
                      </EmptyState>
                    )
                  )}
                </>
              )}
              <div className="table-footer">
                <span>
                  Up to 100 matching contacts ·{" "}
                  <span className="scroll-hint">Scroll for more columns</span>
                </span>
              </div>
            </section>
          )}
          {view === "connections" && (
            <div className="connections-layout">
              <section className="sak-panel">
                <div className="panel-heading compact">
                  <div>
                    <h2>Workspace services</h2>
                    <p>
                      Observed service state, rather than installed-connector
                      status.
                    </p>
                  </div>
                  <Button onClick={checkHealth}>
                    <Icon name="refresh" />
                    Check again
                  </Button>
                </div>
                <dl className="connection-facts">
                  <div>
                    <dt>CRM backend</dt>
                    <dd>
                      <Badge
                        tone={
                          healthError ? "error" : health ? "success" : "neutral"
                        }
                      >
                        {healthError
                          ? "Unavailable"
                          : health
                            ? "Reachable"
                            : "Checking"}
                      </Badge>
                    </dd>
                  </div>
                  <div>
                    <dt>Database</dt>
                    <dd>
                      {health?.database ? (
                        <Badge
                          tone={
                            health.database.status === "connected"
                              ? "success"
                              : "error"
                          }
                        >
                          {health.database.engine === "postgresql"
                            ? "PostgreSQL"
                            : "SQLite"}{" "}
                          · {health.database.status}
                        </Badge>
                      ) : (
                        "Not verified"
                      )}
                    </dd>
                  </div>
                  <div>
                    <dt>Last service check</dt>
                    <dd>
                      {healthCheckedAt
                        ? `${dateTime(healthCheckedAt)} PKT`
                        : "Not checked"}
                    </dd>
                  </div>
                </dl>
              </section>
              <ConnectionGuides />
              <section className="sak-panel">
                <h3>Shared records, visible history</h3>
                <p>
                  Changes made through either assistant appear in the enquiry’s
                  activity history, with the actor, source and time. Review that
                  history to confirm the result of each action.
                </p>
                <Button onClick={() => navigate("inbox")}>
                  View enquiries
                  <Icon name="arrow" />
                </Button>
              </section>
              {testMode && (
                <section className="sak-panel">
                  <h3>Pilot account</h3>
                  <p>
                    This selector changes the fictional user used for local and
                    staging demonstrations. It is not staff sign-in.
                  </p>
                  <label htmlFor="pilot-user">Fictional workspace user</label>
                  <select
                    id="pilot-user"
                    value={userId}
                    onChange={(e) => changeUser(e.target.value)}
                  >
                    {users.map((u) => (
                      <option key={u.id} value={u.id}>
                        {u.name} · {label(u.role_id.replace(/^role-/, ""))}
                      </option>
                    ))}
                  </select>
                </section>
              )}
            </div>
          )}
          <footer className="workspace-footer">
            <span>SAK OS · SAK Law Chamber</span>
            <span className="workspace-footer-links">
              <Link href="/privacy-policy">Privacy</Link>
              <Link href="/terms-and-conditions">Terms</Link>
              <span>Times shown in Asia/Karachi</span>
            </span>
          </footer>
        </main>
      </div>
    </div>
  );
}
