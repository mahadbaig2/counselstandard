"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useState, type FormEvent, type ReactNode } from "react";
import { NeonSignOut } from "../../components/neon-account-form";
import { WorkspaceAssistantPanel } from "./workspace-assistant";
import { WorkspaceProvider, useWorkspace } from "./workspace-context";

type NavItem = {
  href: string;
  label: string;
  group: "Casework" | "Channels & Knowledge" | "Administration";
  matchExact?: boolean;
};

function buildNav(firmId: string): NavItem[] {
  const root = `/workspaces/${encodeURIComponent(firmId)}`;
  return [
    { href: root, label: "Overview", group: "Casework", matchExact: true },
    { href: `${root}/enquiries`, label: "Enquiries & Matters", group: "Casework" },
    { href: `${root}/inbox`, label: "WhatsApp Inbox", group: "Casework" },
    { href: `${root}/knowledge`, label: "Knowledge & AI", group: "Channels & Knowledge" },
    { href: `${root}/intake`, label: "Website Intake", group: "Channels & Knowledge" },
    { href: `${root}/integrations`, label: "Integrations", group: "Channels & Knowledge" },
    { href: `${root}/operations`, label: "Operations & Data", group: "Administration" },
    { href: `${root}/team`, label: "Team & Roles", group: "Administration" },
    { href: `${root}/billing`, label: "Billing & Support", group: "Administration" },
    { href: `${root}/settings`, label: "Settings", group: "Administration" },
  ];
}

function ShellInner({ children }: { children: ReactNode }) {
  const pathname = usePathname();
  const router = useRouter();
  const { firmId, firm, firms, overview, loading, error, assistantOpen, setAssistantOpen } = useWorkspace();
  const [searchQuery, setSearchQuery] = useState("");
  const [mobileNavOpen, setMobileNavOpen] = useState(false);

  const navItems = buildNav(firmId);
  const groups: NavItem["group"][] = ["Casework", "Channels & Knowledge", "Administration"];
  const activeItem =
    navItems.find((item) => (item.matchExact ? pathname === item.href : pathname?.startsWith(item.href))) ?? navItems[0];

  const attentionCount = (overview?.overdue_enquiries ?? 0) + (overview?.unassigned_enquiries ?? 0);

  function submitSearch(event: FormEvent) {
    event.preventDefault();
    const q = searchQuery.trim();
    router.push(`/workspaces/${encodeURIComponent(firmId)}/enquiries${q ? `?q=${encodeURIComponent(q)}` : ""}`);
  }

  return (
    <div className="min-h-screen bg-[#F8FAFC] text-[#172334] flex flex-col lg:flex-row">
      {/* Persistent Sidebar */}
      <aside className="border-b border-[#DCE2EA] bg-white lg:w-64 lg:shrink-0 lg:border-b-0 lg:border-r flex flex-col justify-between">
        <div className="p-4 space-y-5">
          <div className="flex items-center justify-between gap-2">
            <div>
              <p className="text-[11px] font-semibold uppercase tracking-wider text-[#526174]">Counsel Standard</p>
              <p className="text-sm font-semibold text-[#172334] truncate">{firm?.name ?? "Loading firm…"}</p>
            </div>
            <button
              type="button"
              onClick={() => setMobileNavOpen((v) => !v)}
              className="lg:hidden rounded border border-[#DCE2EA] px-2.5 py-1 text-xs font-medium text-[#172334]"
            >
              {mobileNavOpen ? "Close" : "Menu"}
            </button>
          </div>

          {/* Persistent Firm Switcher */}
          <div className="space-y-1.5">
            <label htmlFor="firm-switcher" className="text-[11px] font-semibold uppercase tracking-wider text-[#526174]">
              Active Firm
            </label>
            <select
              id="firm-switcher"
              value={firmId}
              onChange={(e) => {
                if (e.target.value === "__new__") router.push("/workspaces?new=1");
                else if (e.target.value === "__demo__") router.push("/workspaces/demo");
                else router.push(`/workspaces/${encodeURIComponent(e.target.value)}`);
              }}
              className="w-full rounded border border-[#DCE2EA] bg-white px-2.5 py-1.5 text-xs font-medium text-[#172334]"
            >
              {firms.length > 0 ? (
                firms.map((f) => (
                  <option key={f.organization_id} value={f.organization_id}>
                    {f.name} ({f.country ?? f.jurisdiction ?? "—"})
                  </option>
                ))
              ) : (
                <option value={firmId}>{firm?.name ?? firmId}</option>
              )}
              <option value="__new__">+ New firm workspace</option>
              <option value="__demo__">Open demo workspace</option>
            </select>
          </div>

          <nav
            aria-label="Workspace sections"
            className={`${mobileNavOpen ? "block" : "hidden"} lg:block space-y-4`}
          >
            {groups.map((group) => (
              <div key={group} className="space-y-1">
                <p className="px-2.5 text-[11px] font-semibold uppercase tracking-wider text-[#526174]/80">{group}</p>
                <div className="flex flex-col gap-0.5">
                  {navItems
                    .filter((item) => item.group === group)
                    .map((item) => {
                      const selected = item.matchExact
                        ? pathname === item.href
                        : Boolean(pathname?.startsWith(item.href));
                      return (
                        <Link
                          key={item.href}
                          href={item.href}
                          onClick={() => setMobileNavOpen(false)}
                          aria-current={selected ? "page" : undefined}
                          className={`rounded-md px-2.5 py-2 text-sm font-medium transition ${
                            selected
                              ? "bg-[#EDF3FF] text-[#1648D8] font-semibold"
                              : "text-[#526174] hover:bg-slate-100 hover:text-[#172334]"
                          }`}
                        >
                          {item.label}
                        </Link>
                      );
                    })}
                </div>
              </div>
            ))}
          </nav>
        </div>

        <div className="hidden lg:flex flex-col gap-2 border-t border-[#DCE2EA] p-4">
          <Link href="/workspaces" className="text-xs font-medium text-[#526174] hover:text-[#172334]">
            ← All firm workspaces
          </Link>
          <NeonSignOut />
        </div>
      </aside>

      {/* Main Content + Collapsible Assistant */}
      <div className="flex-1 min-w-0 flex flex-col">
        <header className="sticky top-0 z-20 border-b border-[#DCE2EA] bg-white/95 backdrop-blur px-4 sm:px-6 py-3">
          <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-3">
            <div className="min-w-0">
              <nav aria-label="Breadcrumb" className="flex items-center gap-1.5 text-xs text-[#526174]">
                <Link href="/workspaces" className="hover:text-[#172334]">Workspaces</Link>
                <span>/</span>
                <Link href={`/workspaces/${encodeURIComponent(firmId)}`} className="truncate hover:text-[#172334]">
                  {firm?.name ?? "Firm"}
                </Link>
                <span>/</span>
                <span className="font-medium text-[#172334]">{activeItem.label}</span>
              </nav>
              <div className="flex items-center gap-2 mt-0.5">
                <h1 className="text-base sm:text-lg font-semibold text-[#172334] truncate">{activeItem.label}</h1>
                {firm && (
                  <span className="hidden sm:inline-block rounded bg-slate-100 px-2 py-0.5 text-[11px] font-medium text-[#526174]">
                    {firm.country ?? firm.jurisdiction ?? "—"} · {firm.currency ?? "—"} · {firm.timezone}
                  </span>
                )}
              </div>
            </div>

            <div className="flex items-center gap-2 sm:gap-3">
              <form onSubmit={submitSearch} className="hidden md:flex items-center">
                <input
                  type="search"
                  aria-label="Search enquiries and contacts"
                  placeholder="Search cases or contacts…"
                  value={searchQuery}
                  onChange={(e) => setSearchQuery(e.target.value)}
                  className="w-52 rounded-md border border-[#DCE2EA] bg-[#F8FAFC] px-3 py-1.5 text-xs text-[#172334] min-h-0"
                />
              </form>

              <Link
                href={`/workspaces/${encodeURIComponent(firmId)}/enquiries?queue=overdue`}
                className="rounded-md border border-[#DCE2EA] bg-white px-2.5 py-1.5 text-xs font-medium text-[#172334] hover:bg-slate-50"
                title="Attention queue (overdue & unassigned)"
              >
                Alerts {attentionCount > 0 ? `(${attentionCount})` : ""}
              </Link>

              <button
                type="button"
                onClick={() => setAssistantOpen((open) => !open)}
                aria-expanded={assistantOpen}
                className={`rounded-md border px-3 py-1.5 text-xs font-semibold transition ${
                  assistantOpen
                    ? "border-[#1648D8] bg-[#EDF3FF] text-[#1648D8]"
                    : "border-[#DCE2EA] bg-white text-[#172334] hover:bg-slate-50"
                }`}
              >
                {assistantOpen ? "Hide Assistant" : "Case Assistant"}
              </button>

              <div className="lg:hidden">
                <NeonSignOut />
              </div>
            </div>
          </div>
        </header>

        <div className="flex-1 min-w-0 flex flex-col lg:flex-row">
          <main className="flex-1 min-w-0 p-4 sm:p-6">
            <div className="mx-auto max-w-6xl space-y-6">
              {error && (
                <p role="alert" className="rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">
                  {error}
                </p>
              )}
              {loading && !error && <p role="status" className="text-sm text-[#526174]">Loading workspace…</p>}
              {!loading && !error && firm && children}
            </div>
          </main>

          {assistantOpen && (
            <WorkspaceAssistantPanel
              firmId={firmId}
              firmName={firm?.name ?? "Firm"}
              onClose={() => setAssistantOpen(false)}
            />
          )}
        </div>
      </div>
    </div>
  );
}

export function WorkspaceShell({ firmId, children }: { firmId: string; children: ReactNode }) {
  return (
    <WorkspaceProvider firmId={firmId}>
      <ShellInner>{children}</ShellInner>
    </WorkspaceProvider>
  );
}
