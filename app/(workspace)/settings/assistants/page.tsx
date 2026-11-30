import { ConnectionGuides } from "@/app/components/connection-guides";

export default function AssistantsSettingsPage() {
  return (
    <main className="max-w-5xl mx-auto p-6 space-y-5">
      <h1 className="text-xl font-semibold text-[#172334]">AI assistant connections</h1>
      <p className="text-sm text-[#526174]">
        The inherited MCP gateway is available for local fictional testing. No Claude or ChatGPT account is verified as connected to a firm. Firm-scoped authentication, consent, tool permissions and revocation must pass before customer use.
      </p>
      <div className="rounded border border-amber-200 bg-amber-50 p-4 text-sm text-amber-900" role="status">
        Setup pending. Never paste a shared token or customer information into a demo connector.
      </div>
      <ConnectionGuides />
    </main>
  );
}
