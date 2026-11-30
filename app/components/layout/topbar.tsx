"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { initials } from "../../lib/crm";
import { useStaff } from "../staff-gate";
import { getPresentationMode, signOut } from "../../lib/auth";

export function Topbar({
  assistantOpen,
  onToggleAssistant,
}: {
  assistantOpen?: boolean;
  onToggleAssistant?: () => void;
} = {}) {
  const router = useRouter();
  const { profile, testMode } = useStaff();
  const [search, setSearch] = useState("");
  const [menuOpen, setMenuOpen] = useState(false);
  const [presentationMode, setPresentationModeState] = useState(true);

  const cleanName = profile.name.replace(/\s*\(Legacy Alias\)/i, "");

  useEffect(() => {
    const syncMode = () => setPresentationModeState(getPresentationMode());
    syncMode();
    window.addEventListener("counsel-presentation-mode-changed", syncMode);
    return () => window.removeEventListener("counsel-presentation-mode-changed", syncMode);
  }, []);

  function handleSearchSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (search.trim()) {
      router.push(`/enquiries?search=${encodeURIComponent(search.trim())}`);
    }
  }

  function switchPersona(userId: string) {
    if (typeof window !== "undefined") {
      localStorage.setItem("counsel-test-user", userId);
      window.location.reload();
    }
  }

  return (
    <header className="h-[52px] bg-[#1648D8] text-white flex items-center justify-between px-4 z-30 select-none shadow-sm flex-shrink-0">
      {/* Brand Wordmark & Global Nav Info */}
      <div className="flex items-center gap-6">
        <Link
          href="/overview"
          className="flex items-center gap-2 tracking-tight group"
          title="Counsel Standard Operations Workspace"
        >
          <span className="font-bold text-[17px] tracking-wide text-white group-hover:opacity-90 transition-opacity">
            COUNSEL STANDARD
          </span>
          <span className="text-[10px] font-semibold tracking-wider uppercase px-1.5 py-0.5 rounded bg-blue-500/40 text-blue-100 border border-blue-400/30">
            Operations
          </span>
        </Link>
      </div>

      {/* Global Search Bar */}
      <div className="flex-1 max-w-md mx-6">
        <form onSubmit={handleSearchSubmit} className="relative">
          <input
            type="search"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search enquiries by reference, client or service…"
            className="w-full h-8 pl-8 pr-12 text-xs bg-white/10 text-white placeholder-white/60 border border-white/20 rounded focus:bg-white focus:text-[#172334] focus:placeholder-gray-400 focus:outline-none focus:ring-2 focus:ring-white/50 transition-all"
          />
          <svg
            className="w-3.5 h-3.5 absolute left-2.5 top-2.5 text-white/60 pointer-events-none"
            fill="none"
            viewBox="0 0 24 24"
            stroke="currentColor"
          >
            <path
              strokeLinecap="round"
              strokeLinejoin="round"
              strokeWidth={2}
              d="M21 21l-6-6m2-5a7 7 0 11-14 0 7 7 0 0114 0z"
            />
          </svg>
          <kbd className="absolute right-2 top-2 text-[10px] text-white/60 bg-white/10 px-1 rounded pointer-events-none font-mono">
            /
          </kbd>
        </form>
      </div>

      {/* Right Action Tools & Account Menu */}
      <div className="flex items-center gap-3">
        {/* Quick New Intake CTA */}
        <Link
          href="/enquiries/new"
          className="hidden sm:inline-flex items-center gap-1.5 h-7 px-3 text-xs font-semibold rounded bg-white !text-[#1648D8] hover:bg-blue-50 transition-colors shadow-sm"
        >
          <svg className="w-3.5 h-3.5 text-[#1648D8]" fill="none" viewBox="0 0 24 24" stroke="currentColor">
            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2.5} d="M12 4v16m8-8H4" />
          </svg>
          New enquiry
        </Link>

        {/* AI Assistant Toggle Button */}
        {onToggleAssistant && (
          <button
            type="button"
            onClick={onToggleAssistant}
            title={assistantOpen ? "Collapse AI Assistant" : "Open AI Assistant"}
            className={`inline-flex items-center gap-1.5 h-7 px-2.5 text-xs font-semibold rounded border transition-colors ${
              assistantOpen
                ? "bg-white/20 !text-white border-white/40 hover:bg-white/25"
                : "bg-white/10 !text-white border-white/25 hover:bg-white/20"
            }`}
          >
            <svg className="w-3.5 h-3.5 text-white" viewBox="0 0 24 24" fill="currentColor">
              <path d="M9.813 15.904L9 18.75l-.813-2.846a4.5 4.5 0 00-3.09-3.09L2.25 12l2.846-.813a4.5 4.5 0 003.09-3.09L9 5.25l.813 2.846a4.5 4.5 0 003.09 3.09L15.75 12l-2.846.813a4.5 4.5 0 00-3.09 3.09zM18.259 8.715L18 9.75l-.259-1.035a3.375 3.375 0 00-2.455-2.456L14.25 6l1.036-.259a3.375 3.375 0 002.455-2.456L18 2.25l.259 1.035a3.375 3.375 0 002.456 2.456L21.75 6l-1.035.259a3.375 3.375 0 00-2.456 2.456z" />
            </svg>
            <span className="hidden md:inline">AI Assistant</span>
          </button>
        )}

        {/* Developer Role Switcher (Hidden in Presentation Mode) */}
        {testMode && !presentationMode && (
          <div className="hidden lg:flex items-center gap-1 bg-white/10 p-0.5 rounded text-[11px] border border-white/15">
            <button
              onClick={() => switchPersona("usr-demo-manager")}
              className={`px-2 py-0.5 rounded transition-colors ${
                profile.id === "usr-demo-manager" || profile.id === "usr-test-manager-001"
                  ? "bg-white text-[#1648D8] font-medium"
                  : "text-white/80 hover:text-white"
              }`}
              title="Eleanor Vance (Management)"
            >
              Eleanor (Mgmt)
            </button>
            <button
              onClick={() => switchPersona("usr-demo-solicitor")}
              className={`px-2 py-0.5 rounded transition-colors ${
                profile.id === "usr-demo-solicitor" || profile.id === "usr-test-staff-001"
                  ? "bg-white text-[#1648D8] font-medium"
                  : "text-white/80 hover:text-white"
              }`}
              title="Marcus Thorne (Intake & Client Services)"
            >
              Marcus (Intake)
            </button>
            <button
              onClick={() => switchPersona("usr-demo-reviewer")}
              className={`px-2 py-0.5 rounded transition-colors ${
                profile.id === "usr-demo-reviewer" || profile.id === "usr-test-restricted-001"
                  ? "bg-white text-[#1648D8] font-medium"
                  : "text-white/80 hover:text-white"
              }`}
              title="Sophie Chen (Associate - Restricted)"
            >
              Sophie (Assoc)
            </button>
          </div>
        )}

        {/* Account Menu Toggle */}
        <div className="relative">
          <button
            onClick={() => setMenuOpen(!menuOpen)}
            className="flex items-center gap-2 p-1 rounded hover:bg-white/10 text-left transition-colors"
            aria-expanded={menuOpen}
          >
            <div className="w-7 h-7 rounded-full bg-white text-[#1648D8] font-bold text-xs flex items-center justify-center border border-white/40">
              {initials(cleanName)}
            </div>
            <div className="hidden md:block leading-tight text-right pr-1">
              <div className="text-xs font-medium text-white">{cleanName}</div>
              <div className="text-[10px] text-blue-200">{profile.role_name}</div>
            </div>
            <svg className="w-3.5 h-3.5 text-white/70" fill="none" viewBox="0 0 24 24" stroke="currentColor">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M19 9l-7 7-7-7" />
            </svg>
          </button>

          {/* Account Dropdown */}
          {menuOpen && (
            <>
              <div className="fixed inset-0 z-40" onClick={() => setMenuOpen(false)} />
              <div className="absolute right-0 mt-1 w-56 bg-white rounded-md shadow-lg border border-[#DCE2EA] py-1 z-50 text-[#172334] text-xs">
                <div className="px-3 py-2 border-b border-[#DCE2EA]">
                  <p className="font-semibold">{cleanName}</p>
                  <p className="text-[#526174] truncate">{profile.email}</p>
                  <p className="text-[11px] text-[#1648D8] font-medium mt-0.5">{profile.role_name}</p>
                </div>
                <Link
                  href="/account"
                  onClick={() => setMenuOpen(false)}
                  className="flex items-center gap-2 px-3 py-2 hover:bg-[#F5F7FA] transition-colors"
                >
                  <svg className="w-4 h-4 text-[#526174]" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M16 7a4 4 0 11-8 0 4 4 0 018 0zM12 14a7 7 0 00-7 7h14a7 7 0 00-7-7z" />
                  </svg>
                  Personal account
                </Link>
                <Link
                  href="/settings"
                  onClick={() => setMenuOpen(false)}
                  className="flex items-center gap-2 px-3 py-2 hover:bg-[#F5F7FA] transition-colors"
                >
                  <svg className="w-4 h-4 text-[#526174]" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M10.325 4.317c.426-1.756 2.924-1.756 3.35 0a1.724 1.724 0 002.573 1.066c1.543-.94 3.31.826 2.37 2.37a1.724 1.724 0 001.065 2.572c1.756.426 1.756 2.924 0 3.35a1.724 1.724 0 00-1.066 2.573c.94 1.543-.826 3.31-2.37 2.37a1.724 1.724 0 00-2.572 1.065c-.426 1.756-2.924 1.756-3.35 0a1.724 1.724 0 00-2.573-1.066c-1.543.94-3.31-.826-2.37-2.37a1.724 1.724 0 00-1.065-2.572c-1.756-.426-1.756-2.924 0-3.35a1.724 1.724 0 001.066-2.573c-.94-1.543.826-3.31 2.37-2.37.996.608 2.296.07 2.572-1.065z" />
                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M15 12a3 3 0 11-6 0 3 3 0 016 0z" />
                  </svg>
                  Workspace settings
                </Link>
                {profile.permissions.includes("users:manage") && (
                  <Link
                    href="/settings/team"
                    onClick={() => setMenuOpen(false)}
                    className="flex items-center gap-2 px-3 py-2 hover:bg-[#F5F7FA] transition-colors"
                  >
                    <svg className="w-4 h-4 text-[#526174]" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                      <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 4.354a4 4 0 110 5.292M15 21H3v-1a6 6 0 0112 0v1zm0 0h6v-1a6 6 0 00-9-5.197M13 7a4 4 0 11-8 0 4 4 0 018 0z" />
                    </svg>
                    Team & access
                  </Link>
                )}
                <div className="border-t border-[#DCE2EA] my-1" />
                <button
                  onClick={() => signOut()}
                  className="w-full flex items-center gap-2 px-3 py-2 hover:bg-red-50 text-[#B91C1C] text-left transition-colors"
                >
                  <svg className="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M17 16l4-4m0 0l-4-4m4 4H7m6 4v1a3 3 0 01-3 3H6a3 3 0 01-3-3V7a3 3 0 013-3h4a3 3 0 013 3v1" />
                  </svg>
                  Sign out
                </button>
              </div>
            </>
          )}
        </div>
      </div>
    </header>
  );
}
