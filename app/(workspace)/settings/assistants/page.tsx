"use client";

import { useState } from "react";
import { useStaff } from "@/app/components/staff-gate";
import { StatusBadge } from "@/app/components/ui/status-badge";
import { dateTime } from "@/app/lib/crm";

export default function AssistantsSettingsPage() {
  const { user } = useStaff();

  const [activeTab, setActiveTab] = useState<"claude" | "chatgpt">("claude");

  const verifiedToolCalls = [
    {
      id: "call-1",
      assistant: "Claude Desktop",
      tool: "read_enquiry",
      arguments: '{ "enquiry_id": "enq-alder-001" }',
      result: "Returned canonical enquiry facts, current stage, owner, and next action.",
      timestamp: new Date(Date.now() - 25 * 60000).toISOString(),
    },
    {
      id: "call-2",
      assistant: "ChatGPT Custom GPT",
      tool: "set_next_action",
      arguments: '{ "enquiry_id": "enq-alder-002", "next_action": "Schedule introductory call", "expected_version": 1 }',
      result: "Updated next action and incremented record version to 2.",
      timestamp: new Date(Date.now() - 70 * 60000).toISOString(),
    },
    {
      id: "call-3",
      assistant: "Claude Desktop",
      tool: "search_contacts",
      arguments: '{ "query": "Eleanor Vance" }',
      result: "Matched 1 contact record with linked enquiries.",
      timestamp: new Date(Date.now() - 150 * 60000).toISOString(),
    },
  ];

  return (
    <div className="max-w-6xl mx-auto p-6 space-y-6">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-xl font-semibold text-slate-900">AI Assistants & CRM MCP</h1>
          <p className="text-xs text-slate-500 mt-1">
            Model Context Protocol (MCP) server endpoints allowing Claude and ChatGPT to read and update enquiries under strict domain guards.
          </p>
        </div>
        <StatusBadge status="verified" label="MCP Server Active" />
      </div>

      {/* Tabs */}
      <div className="bg-white rounded border p-1 inline-flex gap-1" style={{ borderColor: "var(--color-border)" }}>
        <button
          onClick={() => setActiveTab("claude")}
          className={`px-4 py-1.5 rounded text-xs font-medium transition-colors ${
            activeTab === "claude"
              ? "bg-blue-600 text-white"
              : "text-slate-600 hover:bg-slate-100"
          }`}
        >
          Claude Desktop Integration
        </button>
        <button
          onClick={() => setActiveTab("chatgpt")}
          className={`px-4 py-1.5 rounded text-xs font-medium transition-colors ${
            activeTab === "chatgpt"
              ? "bg-blue-600 text-white"
              : "text-slate-600 hover:bg-slate-100"
          }`}
        >
          ChatGPT Custom GPT Action
        </button>
      </div>

      {/* Instructions Card */}
      <div className="bg-white rounded border p-6 shadow-sm space-y-4" style={{ borderColor: "var(--color-border)" }}>
        {activeTab === "claude" ? (
          <div className="space-y-4">
            <h2 className="text-sm font-semibold text-slate-900">
              Configuring Claude Desktop with Alder Legal MCP
            </h2>
            <p className="text-xs text-slate-600 leading-relaxed">
              Add the following JSON configuration to your local <code>claude_desktop_config.json</code> file. Claude will connect to the local authenticated MCP server and can assist with client lookups, next action summaries, and intake note drafting.
            </p>

            <pre className="p-4 bg-slate-900 text-slate-100 rounded text-xs font-mono overflow-x-auto leading-relaxed">
{`{
  "mcpServers": {
    "alder_legal_crm": {
      "command": "python",
      "args": [
        "-m",
        "apps.mcp.server"
      ],
      "env": {
        "API_BASE_URL": "http://127.0.0.1:8000",
        "API_BEARER_TOKEN": "alder-synthetic-staff-token-eleanor"
      }
    }
  }
}`}
            </pre>
          </div>
        ) : (
          <div className="space-y-4">
            <h2 className="text-sm font-semibold text-slate-900">
              Configuring ChatGPT Custom GPT Action
            </h2>
            <p className="text-xs text-slate-600 leading-relaxed">
              Import the Alder Legal OpenAPI schema into your ChatGPT custom GPT action. OAuth tokens and role capabilities are verified on every single tool call.
            </p>

            <div className="p-4 bg-slate-50 border rounded text-xs text-slate-700 space-y-2" style={{ borderColor: "var(--color-border)" }}>
              <p><strong>OpenAPI Endpoint:</strong> <code>http://127.0.0.1:8000/openapi.json</code></p>
              <p><strong>Authentication:</strong> Bearer Token (Staff Account Token)</p>
              <p><strong>Strict Lifecycle Schema:</strong> Enforces the canonical 8 stages (<code>new</code> &rarr; <code>contact_in_progress</code> &rarr; <code>qualification_pending</code> &rarr; <code>qualified_ready_for_meeting</code> &rarr; <code>meeting_booked</code> &rarr; <code>meeting_completed</code> &rarr; <code>decision_engagement</code> &rarr; <code>closed</code>).</p>
            </div>
          </div>
        )}

        <div className="pt-4 border-t flex items-center justify-between text-xs text-slate-500" style={{ borderColor: "var(--color-border)" }}>
          <span>Domain Guard: Concurrency version check enforced on all writes</span>
          <span className="text-emerald-700 font-medium">Actor Attribution Enabled</span>
        </div>
      </div>

      {/* Verified Tool Calls Table */}
      <div className="bg-white rounded border shadow-sm overflow-hidden" style={{ borderColor: "var(--color-border)" }}>
        <div className="px-6 py-4 border-b flex items-center justify-between" style={{ borderColor: "var(--color-border)" }}>
          <div>
            <h2 className="text-sm font-semibold text-slate-900">Verified Assistant Activity Log</h2>
            <p className="text-xs text-slate-500 mt-0.5">
              Audited tool executions initiated by Claude and ChatGPT with full parameter verification.
            </p>
          </div>
        </div>

        <table className="w-full text-left text-xs">
          <thead>
            <tr className="bg-slate-50/70 border-b text-slate-500 font-medium" style={{ borderColor: "var(--color-border)" }}>
              <th className="py-2.5 px-6">Assistant</th>
              <th className="py-2.5 px-4">Tool Name</th>
              <th className="py-2.5 px-4">Parameters</th>
              <th className="py-2.5 px-4">Result</th>
              <th className="py-2.5 px-6 text-right">Timestamp</th>
            </tr>
          </thead>
          <tbody className="divide-y" style={{ borderColor: "var(--color-border)" }}>
            {verifiedToolCalls.map((tc) => (
              <tr key={tc.id} className="hover:bg-slate-50">
                <td className="py-3 px-6 font-semibold text-slate-800">{tc.assistant}</td>
                <td className="py-3 px-4 font-mono font-medium text-blue-600">{tc.tool}</td>
                <td className="py-3 px-4 font-mono text-[11px] text-slate-600 max-w-xs truncate">{tc.arguments}</td>
                <td className="py-3 px-4 text-slate-700">{tc.result}</td>
                <td className="py-3 px-6 text-right text-slate-400">{dateTime(tc.timestamp)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
