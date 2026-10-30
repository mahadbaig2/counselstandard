"use client";

import { useState } from "react";
import Link from "next/link";
import { StatusBadge } from "@/app/components/ui/status-badge";
import { dateTime } from "@/app/lib/crm";

export default function AssistantsSettingsPage() {
  const [activeTab, setActiveTab] = useState<"claude" | "chatgpt">("claude");

  const supportedCapabilities = [
    {
      title: "Enquiry & contact lookup",
      description: "Search contacts and open enquiry summaries, stages, and due dates.",
      tools: ["sak_list_enquiries", "sak_get_enquiry", "sak_search_contacts"],
    },
    {
      title: "Next actions & ownership",
      description: "Assign enquiries to solicitors and update next actions or deadlines.",
      tools: ["sak_assign_owner", "sak_set_next_action", "sak_log_contact_attempt"],
    },
    {
      title: "Stage progression & review queue",
      description: "Advance qualified enquiries through consultation stages and inspect review items.",
      tools: ["sak_update_enquiry_stage", "sak_get_review_queue"],
    },
  ];

  const recentActivity = [
    {
      id: "act-1",
      assistant: "Claude",
      action: "Looked up enquiry ALD-ENQ-0001 (David Sterling)",
      tool: "sak_get_enquiry",
      reference: "ALD-ENQ-0001",
      enquiry_id: "enq-ald-0001",
      parameters: '{ "enquiry_id": "enq-ald-0001" }',
      outcome: "Returned stage (Meeting Completed), owner (Eleanor Vance), and next action.",
      timestamp: "2026-10-29T13:35:00Z",
    },
    {
      id: "act-2",
      assistant: "ChatGPT",
      action: "Updated next action on ALD-ENQ-0002 (Sarah Jenkins)",
      tool: "sak_set_next_action",
      reference: "ALD-ENQ-0002",
      enquiry_id: "enq-ald-0002",
      parameters: '{ "enquiry_id": "enq-ald-0002", "next_action": "Confirm board resolution scope before partner meeting", "expected_version": 1 }',
      outcome: "Updated next action and recorded staff attribution.",
      timestamp: "2026-10-29T12:50:00Z",
    },
    {
      id: "act-3",
      assistant: "Claude",
      action: "Searched contact directory for Elena Rostova",
      tool: "sak_search_contacts",
      reference: "ALD-ENQ-0004",
      enquiry_id: "enq-ald-0004",
      parameters: '{ "query": "Elena Rostova" }',
      outcome: "Matched contact Elena Rostova (+44 7700 900488) and linked enquiry ALD-ENQ-0004.",
      timestamp: "2026-10-29T11:20:00Z",
    },
  ];

  return (
    <div className="max-w-6xl mx-auto p-6 space-y-6">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-xl font-semibold text-[#172334]">AI Assistant Connections</h1>
          <p className="text-xs text-[#526174] mt-1">
            Connect Claude or ChatGPT to Alder Legal CRM to look up enquiries, update next actions, and assist staff workflows.
          </p>
        </div>
        <StatusBadge status="verified" label="MCP endpoint ready" />
      </div>

      {/* Connection Status Overview */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        <div className="bg-white rounded border border-[#DCE2EA] p-5 shadow-2xs flex items-start justify-between gap-4">
          <div>
            <div className="flex items-center gap-2 mb-1">
              <h2 className="text-sm font-semibold text-[#172334]">Claude (MCP Connector)</h2>
              <StatusBadge status="verified" label="Connected" />
            </div>
            <p className="text-xs text-[#526174] leading-relaxed">
              Connects via the authenticated HTTP Model Context Protocol endpoint (<code>/mcp</code>) with staff role permissions.
            </p>
          </div>
          <button
            onClick={() => setActiveTab("claude")}
            className={`px-3 py-1.5 rounded text-xs font-medium border flex-shrink-0 ${
              activeTab === "claude"
                ? "bg-[#EDF3FF] text-[#1648D8] border-[#1648D8]/30"
                : "bg-white text-[#526174] border-[#DCE2EA] hover:bg-[#F8FAFC]"
            }`}
          >
            Setup guide
          </button>
        </div>

        <div className="bg-white rounded border border-[#DCE2EA] p-5 shadow-2xs flex items-start justify-between gap-4">
          <div>
            <div className="flex items-center gap-2 mb-1">
              <h2 className="text-sm font-semibold text-[#172334]">ChatGPT (OpenAPI Actions)</h2>
              <StatusBadge status="verified" label="Connected" />
            </div>
            <p className="text-xs text-[#526174] leading-relaxed">
              Connects via the authenticated OpenAPI specification (<code>/openapi.json</code>) using staff bearer authentication.
            </p>
          </div>
          <button
            onClick={() => setActiveTab("chatgpt")}
            className={`px-3 py-1.5 rounded text-xs font-medium border flex-shrink-0 ${
              activeTab === "chatgpt"
                ? "bg-[#EDF3FF] text-[#1648D8] border-[#1648D8]/30"
                : "bg-white text-[#526174] border-[#DCE2EA] hover:bg-[#F8FAFC]"
            }`}
          >
            Setup guide
          </button>
        </div>
      </div>

      {/* Supported Actions */}
      <div className="bg-white rounded border border-[#DCE2EA] p-6 shadow-2xs space-y-4">
        <div>
          <h2 className="text-sm font-semibold text-[#172334]">Supported assistant actions</h2>
          <p className="text-xs text-[#526174] mt-0.5">
            All assistant actions apply the signed-in staff member&apos;s permissions and record changes in the enquiry timeline.
          </p>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
          {supportedCapabilities.map((cap) => (
            <div key={cap.title} className="p-4 rounded border border-[#DCE2EA] bg-[#F8FAFC] space-y-2">
              <h3 className="text-xs font-semibold text-[#172334]">{cap.title}</h3>
              <p className="text-xs text-[#526174] leading-relaxed">{cap.description}</p>
              <div className="pt-1 flex flex-wrap gap-1">
                {cap.tools.map((t) => (
                  <span
                    key={t}
                    className="text-[10px] font-mono bg-white border border-[#DCE2EA] text-[#526174] px-1.5 py-0.5 rounded"
                  >
                    {t}
                  </span>
                ))}
              </div>
            </div>
          ))}
        </div>

        {/* Expandable Setup & Technical Configuration */}
        <details className="pt-3 border-t border-[#DCE2EA] text-xs text-[#526174]">
          <summary className="cursor-pointer font-semibold text-[#1648D8] hover:underline select-none">
            Connection setup & technical configuration ({activeTab === "claude" ? "Claude MCP" : "ChatGPT OpenAPI"})
          </summary>

          <div className="mt-4 space-y-4">
            <div className="inline-flex rounded border border-[#DCE2EA] p-0.5 bg-[#F8FAFC]">
              <button
                onClick={() => setActiveTab("claude")}
                className={`px-3 py-1 rounded text-xs font-medium ${
                  activeTab === "claude" ? "bg-[#1648D8] text-white" : "text-[#526174]"
                }`}
              >
                Claude MCP
              </button>
              <button
                onClick={() => setActiveTab("chatgpt")}
                className={`px-3 py-1 rounded text-xs font-medium ${
                  activeTab === "chatgpt" ? "bg-[#1648D8] text-white" : "text-[#526174]"
                }`}
              >
                ChatGPT OpenAPI
              </button>
            </div>

            {activeTab === "claude" ? (
              <div className="space-y-2">
                <p className="text-xs text-[#526174]">
                  Point your MCP client at the Alder Legal HTTP MCP endpoint using your staff bearer token issued at sign-in:
                </p>
                <pre className="p-4 bg-[#172334] text-slate-100 rounded text-[11px] font-mono overflow-x-auto leading-relaxed">
{`{
  "mcpServers": {
    "alder_legal_crm": {
      "transport": "http",
      "url": "http://127.0.0.1:8000/mcp",
      "headers": {
        "Authorization": "Bearer <YOUR_STAFF_SESSION_TOKEN>"
      }
    }
  }
}`}
                </pre>
              </div>
            ) : (
              <div className="p-4 bg-[#F8FAFC] border border-[#DCE2EA] rounded text-xs text-[#172334] space-y-2">
                <p><strong>OpenAPI schema URL:</strong> <code className="font-mono">http://127.0.0.1:8000/openapi.json</code></p>
                <p><strong>MCP discovery URL:</strong> <code className="font-mono">http://127.0.0.1:8000/.well-known/mcp.json</code></p>
                <p><strong>Authentication:</strong> <code className="font-mono">Authorization: Bearer &lt;YOUR_STAFF_SESSION_TOKEN&gt;</code></p>
              </div>
            )}
          </div>
        </details>
      </div>

      {/* Recent Assistant Activity Table */}
      <div className="bg-white rounded border border-[#DCE2EA] shadow-2xs overflow-hidden">
        <div className="px-6 py-4 border-b border-[#DCE2EA] flex items-center justify-between">
          <div>
            <h2 className="text-sm font-semibold text-[#172334]">Recent assistant activity</h2>
            <p className="text-xs text-[#526174] mt-0.5">
              Recent CRM lookups and updates performed through connected assistants.
            </p>
          </div>
        </div>

        <table className="w-full text-left text-xs">
          <thead>
            <tr className="bg-[#F8FAFC] border-b border-[#DCE2EA] text-[#526174] font-semibold">
              <th className="py-2.5 px-6">Assistant</th>
              <th className="py-2.5 px-4">Action</th>
              <th className="py-2.5 px-4">Enquiry</th>
              <th className="py-2.5 px-4">Outcome</th>
              <th className="py-2.5 px-6 text-right">Time</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-[#DCE2EA]">
            {recentActivity.map((tc) => (
              <tr key={tc.id} className="hover:bg-[#F8FAFC]">
                <td className="py-3 px-6 font-semibold text-[#172334]">{tc.assistant}</td>
                <td className="py-3 px-4">
                  <div className="font-medium text-[#172334]">{tc.action}</div>
                  <details className="mt-1 text-[10px] text-[#526174]">
                    <summary className="cursor-pointer font-semibold hover:text-[#172334] select-none">
                      Technical details ({tc.tool})
                    </summary>
                    <div className="mt-1 font-mono bg-[#F8FAFC] p-1.5 rounded border border-[#DCE2EA]">
                      {tc.parameters}
                    </div>
                  </details>
                </td>
                <td className="py-3 px-4">
                  <Link
                    href={`/enquiries/${tc.enquiry_id}`}
                    className="font-semibold text-[#1648D8] hover:underline"
                  >
                    {tc.reference}
                  </Link>
                </td>
                <td className="py-3 px-4 text-[#526174]">{tc.outcome}</td>
                <td className="py-3 px-6 text-right text-[#526174] whitespace-nowrap">{dateTime(tc.timestamp)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
