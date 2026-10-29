"use client";

import { StaffGate } from "../components/staff-gate";
import { Topbar } from "../components/layout/topbar";
import { Sidebar } from "../components/layout/sidebar";

export default function WorkspaceLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <StaffGate>
      <div className="min-h-screen flex flex-col bg-[#F5F7FA] text-[#172334]">
        {/* 52px Royal Blue Topbar */}
        <Topbar />

        {/* Main Body: 216px Sidebar + Dynamic Content Pane */}
        <div className="flex-1 flex overflow-hidden">
          <Sidebar />

          <main className="flex-1 overflow-y-auto bg-[#F5F7FA]">
            {children}
          </main>
        </div>
      </div>
    </StaffGate>
  );
}
