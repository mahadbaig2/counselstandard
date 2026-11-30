"use client";

import { useState, useEffect } from "react";
import { StaffGate } from "../components/staff-gate";
import { Topbar } from "../components/layout/topbar";
import { Sidebar } from "../components/layout/sidebar";
import { AssistantPanel } from "../components/layout/assistant-panel";

export default function WorkspaceLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  const [assistantOpen, setAssistantOpen] = useState(true);

  useEffect(() => {
    const saved = localStorage.getItem("counsel-assistant-panel-open");
    if (saved === "false") {
      setAssistantOpen(false);
    }
  }, []);

  function toggleAssistant() {
    setAssistantOpen((prev) => {
      const next = !prev;
      localStorage.setItem("counsel-assistant-panel-open", String(next));
      return next;
    });
  }

  return (
    <StaffGate>
      <div className="h-screen overflow-hidden flex flex-col bg-[#F5F7FA] text-[#172334]">
        {/* 52px Royal Blue Topbar (Fixed at top of viewport) */}
        <Topbar assistantOpen={assistantOpen} onToggleAssistant={toggleAssistant} />

        {/* Main Body: Fixed Sidebar + Scrollable Center Workspace + Fixed Full-Height AI Assistant */}
        <div className="flex-1 flex min-h-0 overflow-hidden">
          <Sidebar />

          <main
            style={{ scrollbarWidth: "none", msOverflowStyle: "none" }}
            className="flex-1 h-full overflow-y-auto no-scrollbar bg-[#F5F7FA] min-w-0"
          >
            {children}
          </main>

          <AssistantPanel open={assistantOpen} onToggle={toggleAssistant} />
        </div>
      </div>
    </StaffGate>
  );
}
