"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { useStaff } from "../../components/staff-gate";
import { request } from "../../lib/crm";
import { getPresentationMode, setPresentationMode } from "../../lib/auth";

type FirmMembership = { organization_id: string; name: string };

export default function SettingsHubPage() {
  const { profile, testMode } = useStaff();
  const [presentationMode, setPresentationModeState] = useState(true);

  useEffect(() => {
    const sync = () => setPresentationModeState(getPresentationMode());
    sync();
    window.addEventListener("alder-presentation-mode-changed", sync);
    return () => window.removeEventListener("alder-presentation-mode-changed", sync);
  }, []);

  const [memberships, setMemberships] = useState<FirmMembership[]>();
  const [membershipError, setMembershipError] = useState(false);

  useEffect(() => {
    const controller = new AbortController();
    request<FirmMembership[]>("/api/firms", { signal: controller.signal })
      .then((firms) => {
        if (!controller.signal.aborted) setMemberships(firms);
      })
      .catch(() => {
        if (!controller.signal.aborted) setMembershipError(true);
      });
    return () => controller.abort();
  }, []);

  const sections = [
    {
      title: "Automation",
      href: "/settings/automation",
      badge: "5 workflows active",
      description:
        "Review intake routing, document processing, and follow-up reminder schedules.",
      permission: "metrics:read",
      icon: (
        <svg className="w-5 h-5 text-[#1648D8]" fill="none" viewBox="0 0 24 24" stroke="currentColor">
          <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.8} d="M13 10V3L4 14h7v7l9-11h-7z" />
        </svg>
      ),
    },
    {
      title: "Integrations",
      href: "/settings/integrations",
      badge: "4 connected",
      description:
        "Monitor connection status and sync queues for WhatsApp, SharePoint, Asana, and website intake.",
      permission: "metrics:read",
      icon: (
        <svg className="w-5 h-5 text-[#1648D8]" fill="none" viewBox="0 0 24 24" stroke="currentColor">
          <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.8} d="M8 7h12m0 0l-4-4m4 4l-4 4m0 6H4m0 0l4 4m-4-4l4-4" />
        </svg>
      ),
    },
    {
      title: "AI assistant connections",
      href: "/settings/assistants",
      badge: "MCP enabled",
      description:
        "Connect Claude or ChatGPT to Alder Legal using your staff permissions and audit trail.",
      permission: "metrics:read",
      icon: (
        <svg className="w-5 h-5 text-[#1648D8]" fill="none" viewBox="0 0 24 24" stroke="currentColor">
          <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.8} d="M9.75 17L9 20l-1 1h8l-1-1-.75-3M3 13h18M5 17h14a2 2 0 002-2V5a2 2 0 00-2-2H5a2 2 0 00-2 2v10a2 2 0 002 2z" />
        </svg>
      ),
    },
    {
      title: "Team & access",
      href: "/settings/team",
      badge: "3 staff members",
      description:
        "Manage staff accounts, role assignments, and workspace permissions.",
      permission: "users:manage",
      icon: (
        <svg className="w-5 h-5 text-[#1648D8]" fill="none" viewBox="0 0 24 24" stroke="currentColor">
          <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.8} d="M17 20h5v-2a3 3 0 00-5.356-1.857M17 20H7m10 0v-2c0-.656-.126-1.283-.356-1.857M7 20H2v-2a3 3 0 015.356-1.857M7 20v-2c0-.656.126-1.283.356-1.857m0 0a5.002 5.002 0 019.288 0M15 7a3 3 0 11-6 0 3 3 0 016 0z" />
        </svg>
      ),
    },
    {
      title: "Personal account",
      href: "/account",
      badge: profile.role_name,
      description:
        "Update your display name, London/UK timezone preference, and account security settings.",
      icon: (
        <svg className="w-5 h-5 text-[#1648D8]" fill="none" viewBox="0 0 24 24" stroke="currentColor">
          <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.8} d="M16 7a4 4 0 11-8 0 4 4 0 018 0zM12 14a7 7 0 00-7 7h14a7 7 0 00-7-7z" />
        </svg>
      ),
    },
  ].filter(
    (s) => !s.permission || profile.permissions.includes(s.permission),
  );

  return (
    <div className="p-6 max-w-[1200px] mx-auto space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 pb-4 border-b border-[#DCE2EA]">
        <div>
          <span className="text-[11px] font-bold uppercase tracking-wider text-[#1648D8] block mb-1">
            Administration & configuration
          </span>
          <h1 className="text-2xl font-bold text-[#172334] tracking-tight">
            Settings
          </h1>
          <p className="text-xs text-[#526174] mt-0.5">
            Manage workflows, connected services, assistant access, and team roles for Alder Legal.
          </p>
        </div>
      </div>

      <section className="rounded-lg border border-[#DCE2EA] bg-white p-5" aria-labelledby="firm-memberships-title">
        <h2 id="firm-memberships-title" className="text-base font-bold text-[#172334]">
          Firm memberships
        </h2>
        <div className="mt-2 text-sm text-[#526174]" aria-live="polite">
          {membershipError && <p>Could not load your firm memberships.</p>}
          {!membershipError && !memberships && <p>Loading firm memberships…</p>}
          {memberships?.length === 0 && <p>No firm memberships are assigned to this account.</p>}
          {!!memberships?.length && (
            <ul className="list-disc space-y-1 pl-5">
              {memberships.map((firm) => <li key={firm.organization_id}>{firm.name}</li>)}
            </ul>
          )}
        </div>
      </section>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        {sections.map((sec) => (
          <Link
            key={sec.href}
            href={sec.href}
            className="bg-white rounded-lg border border-[#DCE2EA] p-5 shadow-xs hover:border-[#1648D8]/50 hover:shadow-sm transition-all flex flex-col justify-between group"
          >
            <div>
              <div className="flex items-start justify-between gap-3 mb-3">
                <div className="w-10 h-10 rounded-lg bg-[#EDF3FF] border border-blue-200 flex items-center justify-center">
                  {sec.icon}
                </div>
                <span className="px-2 py-0.5 rounded text-[11px] font-semibold bg-[#F5F7FA] text-[#526174] border border-[#DCE2EA]">
                  {sec.badge}
                </span>
              </div>
              <h2 className="text-base font-bold text-[#172334] group-hover:text-[#1648D8] transition-colors">
                {sec.title}
              </h2>
              <p className="text-xs text-[#526174] mt-1 leading-relaxed">
                {sec.description}
              </p>
            </div>
            <div className="mt-4 pt-3 border-t border-[#DCE2EA] flex items-center justify-between text-xs font-semibold text-[#1648D8]">
              <span>Open {sec.title.toLowerCase()}</span>
              <span className="group-hover:translate-x-0.5 transition-transform">→</span>
            </div>
          </Link>
        ))}
      </div>

      {testMode && (
        <div className="bg-white rounded-lg border border-[#DCE2EA] p-5 shadow-xs flex flex-col sm:flex-row sm:items-center justify-between gap-4">
          <div>
            <h2 className="text-sm font-bold text-[#172334]">
              Workspace shell controls
            </h2>
            <p className="text-xs text-[#526174] mt-0.5">
              Toggle role-switching shortcuts in the top bar for testing permissions across Management, Intake, and Associate roles.
            </p>
          </div>
          <button
            type="button"
            onClick={() => setPresentationMode(!presentationMode)}
            className={`px-3.5 py-2 rounded text-xs font-semibold border transition-colors ${
              presentationMode
                ? "bg-white text-[#172334] border-[#DCE2EA] hover:bg-[#F5F7FA]"
                : "bg-[#1648D8] !text-white border-[#1648D8] hover:bg-[#1039B2]"
            }`}
          >
            {presentationMode ? "Show role switcher in top bar" : "Hide role switcher (clean view)"}
          </button>
        </div>
      )}
    </div>
  );
}

