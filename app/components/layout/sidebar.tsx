"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { useStaff } from "../staff-gate";
import { getPresentationMode } from "../../lib/auth";

interface NavItem {
  href: string;
  label: string;
  icon: (active: boolean) => React.ReactNode;
  requiredPermission?: string;
}

export function Sidebar() {
  const pathname = usePathname();
  const { profile } = useStaff();
  const [presentationMode, setPresentationModeState] = useState(true);
  const inSettingsSection = pathname.startsWith("/settings") || pathname.startsWith("/account");
  const [settingsExpanded, setSettingsExpanded] = useState(true);

  useEffect(() => {
    const syncMode = () => setPresentationModeState(getPresentationMode());
    syncMode();
    window.addEventListener("counsel-presentation-mode-changed", syncMode);
    return () => window.removeEventListener("counsel-presentation-mode-changed", syncMode);
  }, []);

  const navItems: NavItem[] = [
    {
      href: "/overview",
      label: "Overview",
      icon: (active) => (
        <svg
          className={`w-4 h-4 ${active ? "text-[#1648D8]" : "text-[#526174]"}`}
          fill="none"
          viewBox="0 0 24 24"
          stroke="currentColor"
        >
          <path
            strokeLinecap="round"
            strokeLinejoin="round"
            strokeWidth={active ? 2.2 : 1.8}
            d="M4 6a2 2 0 012-2h2a2 2 0 012 2v2a2 2 0 01-2 2H6a2 2 0 01-2-2V6zM14 6a2 2 0 012-2h2a2 2 0 012 2v2a2 2 0 01-2 2h-2a2 2 0 01-2-2V6zM4 16a2 2 0 012-2h2a2 2 0 012 2v2a2 2 0 01-2 2H6a2 2 0 01-2-2v-2zM14 16a2 2 0 012-2h2a2 2 0 012 2v2a2 2 0 01-2 2h-2a2 2 0 01-2-2v-2z"
          />
        </svg>
      ),
    },
    {
      href: "/enquiries",
      label: "Enquiries",
      icon: (active) => (
        <svg
          className={`w-4 h-4 ${active ? "text-[#1648D8]" : "text-[#526174]"}`}
          fill="none"
          viewBox="0 0 24 24"
          stroke="currentColor"
        >
          <path
            strokeLinecap="round"
            strokeLinejoin="round"
            strokeWidth={active ? 2.2 : 1.8}
            d="M9 12h6m-6 4h6m2 5H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z"
          />
        </svg>
      ),
    },
    {
      href: "/conversations",
      label: "Conversations",
      icon: (active) => (
        <svg
          className={`w-4 h-4 ${active ? "text-[#1648D8]" : "text-[#526174]"}`}
          fill="none"
          viewBox="0 0 24 24"
          stroke="currentColor"
        >
          <path
            strokeLinecap="round"
            strokeLinejoin="round"
            strokeWidth={active ? 2.2 : 1.8}
            d="M8 12h.01M12 12h.01M16 12h.01M21 12c0 4.418-4.03 8-9 8a9.863 9.863 0 01-4.255-.949L3 20l1.395-3.72C3.512 15.042 3 13.574 3 12c0-4.418 4.03-8 9-8s9 3.582 9 8z"
          />
        </svg>
      ),
    },
    {
      href: "/reviews",
      label: "Review Queue",
      icon: (active) => (
        <svg
          className={`w-4 h-4 ${active ? "text-[#1648D8]" : "text-[#526174]"}`}
          fill="none"
          viewBox="0 0 24 24"
          stroke="currentColor"
        >
          <path
            strokeLinecap="round"
            strokeLinejoin="round"
            strokeWidth={active ? 2.2 : 1.8}
            d="M9 5H7a2 2 0 00-2 2v12a2 2 0 002 2h10a2 2 0 002-2V7a2 2 0 00-2-2h-2M9 5a2 2 0 002 2h2a2 2 0 002-2M9 5a2 2 0 012-2h2a2 2 0 012 2m-6 9l2 2 4-4"
          />
        </svg>
      ),
    },
    {
      href: "/knowledge",
      label: "Knowledge",
      requiredPermission: "proposals:approve",
      icon: (active) => (
        <svg
          className={`w-4 h-4 ${active ? "text-[#1648D8]" : "text-[#526174]"}`}
          fill="none"
          viewBox="0 0 24 24"
          stroke="currentColor"
        >
          <path
            strokeLinecap="round"
            strokeLinejoin="round"
            strokeWidth={active ? 2.2 : 1.8}
            d="M12 6.253v13m0-13C10.832 5.477 9.246 5 7.5 5S4.168 5.477 3 6.253v13C4.168 18.477 5.754 18 7.5 18s3.332.477 4.5 1.253m0-13C13.168 5.477 14.754 5 16.5 5c1.747 0 3.332.477 4.5 1.253v13C19.832 18.477 18.247 18 16.5 18c-1.746 0-3.332.477-4.5 1.253"
          />
        </svg>
      ),
    },
  ];

  const settingsSubItems = [
    { href: "/settings/automation", label: "Automation", requiredPermission: "metrics:read" },
    { href: "/settings/integrations", label: "Integrations", requiredPermission: "metrics:read" },
    { href: "/settings/assistants", label: "AI assistants", requiredPermission: "metrics:read" },
    { href: "/settings/team", label: "Team & access", requiredPermission: "users:manage" },
    { href: "/account", label: "Personal account" },
  ].filter(
    (sub) => !sub.requiredPermission || profile.permissions.includes(sub.requiredPermission),
  );

  return (
    <aside className="w-[216px] bg-white border-r border-[#DCE2EA] flex flex-col justify-between py-4 select-none flex-shrink-0 overflow-y-auto">
      {/* Navigation Links */}
      <nav className="space-y-1 px-3">
        {navItems.map((item) => {
          if (
            item.requiredPermission &&
            !profile.permissions.includes(item.requiredPermission)
          ) {
            return null;
          }

          const isActive =
            pathname === item.href ||
            (item.href !== "/overview" && pathname.startsWith(item.href));

          return (
            <Link
              key={item.href}
              href={item.href}
              className={`flex items-center gap-3 px-3 py-2 text-xs font-medium rounded transition-colors ${
                isActive
                  ? "bg-[#EDF3FF] text-[#1648D8] font-semibold"
                  : "text-[#172334] hover:bg-[#F5F7FA] hover:text-[#1648D8]"
              }`}
            >
              {item.icon(isActive)}
              <span>{item.label}</span>
            </Link>
          );
        })}

        {/* Settings Hub & Expandable Sub-navigation */}
        <div className="pt-1">
          <div className="flex items-center">
            <Link
              href="/settings"
              onClick={() => setSettingsExpanded(true)}
              className={`flex-1 flex items-center gap-3 px-3 py-2 text-xs font-medium rounded-l transition-colors ${
                pathname === "/settings"
                  ? "bg-[#EDF3FF] text-[#1648D8] font-semibold"
                  : inSettingsSection
                  ? "text-[#1648D8] font-semibold hover:bg-[#F5F7FA]"
                  : "text-[#172334] hover:bg-[#F5F7FA] hover:text-[#1648D8]"
              }`}
            >
              <svg
                className={`w-4 h-4 ${inSettingsSection ? "text-[#1648D8]" : "text-[#526174]"}`}
                fill="none"
                viewBox="0 0 24 24"
                stroke="currentColor"
              >
                <path
                  strokeLinecap="round"
                  strokeLinejoin="round"
                  strokeWidth={inSettingsSection ? 2.2 : 1.8}
                  d="M10.325 4.317c.426-1.756 2.924-1.756 3.35 0a1.724 1.724 0 002.573 1.066c1.543-.94 3.31.826 2.37 2.37a1.724 1.724 0 001.065 2.572c1.756.426 1.756 2.924 0 3.35a1.724 1.724 0 00-1.066 2.573c.94 1.543-.826 3.31-2.37 2.37a1.724 1.724 0 00-2.572 1.065c-.426 1.756-2.924 1.756-3.35 0a1.724 1.724 0 00-2.573-1.066c-1.543.94-3.31-.826-2.37-2.37a1.724 1.724 0 00-1.065-2.572c-1.756-.426-1.756-2.924 0-3.35a1.724 1.724 0 001.066-2.573c-.94-1.543.826-3.31 2.37-2.37.996.608 2.296.07 2.572-1.065z"
                />
                <path
                  strokeLinecap="round"
                  strokeLinejoin="round"
                  strokeWidth={inSettingsSection ? 2.2 : 1.8}
                  d="M15 12a3 3 0 11-6 0 3 3 0 016 0z"
                />
              </svg>
              <span>Settings</span>
            </Link>
            <button
              type="button"
              onClick={() => setSettingsExpanded((prev) => !prev)}
              aria-label={settingsExpanded ? "Collapse settings navigation" : "Expand settings navigation"}
              className="px-2 py-2 text-[#526174] hover:text-[#1648D8] hover:bg-[#F5F7FA] rounded-r transition-colors"
            >
              <svg
                className={`w-3.5 h-3.5 transition-transform duration-150 ${
                  settingsExpanded || inSettingsSection ? "rotate-180" : ""
                }`}
                fill="none"
                viewBox="0 0 24 24"
                stroke="currentColor"
              >
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M19 9l-7 7-7-7" />
              </svg>
            </button>
          </div>

          {(settingsExpanded || inSettingsSection) && (
            <div className="mt-1 ml-5 pl-3 border-l border-[#DCE2EA] space-y-0.5">
              {settingsSubItems.map((sub) => {
                const subActive = pathname === sub.href || pathname.startsWith(sub.href + "/");
                return (
                  <Link
                    key={sub.href}
                    href={sub.href}
                    className={`block px-2.5 py-1.5 text-[11px] rounded transition-colors ${
                      subActive
                        ? "bg-[#EDF3FF] text-[#1648D8] font-semibold"
                        : "text-[#526174] hover:bg-[#F5F7FA] hover:text-[#172334]"
                    }`}
                  >
                    {sub.label}
                  </Link>
                );
              })}
            </div>
          )}
        </div>
      </nav>

      {/* Footer Info (Hidden in Presentation Mode) */}
      {!presentationMode && (
        <div className="px-4 pt-3 border-t border-[#DCE2EA] text-[11px] text-[#526174]">
          <div className="flex items-center gap-1.5 mb-1">
            <span className="w-2 h-2 rounded-full bg-emerald-500 animate-pulse" />
            <span className="font-medium text-[#172334]">Isolated Local Mode</span>
          </div>
          <p className="text-[10px] text-[#526174]/80 leading-tight">
            Synthetic data · Zero outbound calls
          </p>
        </div>
      )}
    </aside>
  );
}
