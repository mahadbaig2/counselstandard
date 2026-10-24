# SAK OS — AI Connection Guide for Barrister Kashif Zubair

> One-time setup. Copy and paste the relevant block below — nothing else required.

---

## 🔑 Connection Details

| | |
|---|---|
| **MCP URL** | `https://badland-compile-movie.ngrok-free.dev/mcp` |
| **Auth Token** | `sak_mcp_staging_token_example_key` |

> **Note:** The URL above is a local tunnel (ngrok). It is active when Mahad's machine is running.  
> For a permanent URL, the backend needs to be deployed to a server.

---

## Option A — Claude Desktop (Recommended)

Claude Desktop has native MCP support. One config block and you're done.

### Step 1 — Open Claude Desktop Settings

`Settings → Developer → Edit Config`

This opens `claude_desktop_config.json`. Add the block below inside `"mcpServers"`:

```json
{
  "mcpServers": {
    "sak-os": {
      "type": "http",
      "url": "https://badland-compile-movie.ngrok-free.dev/mcp",
      "headers": {
        "Authorization": "Bearer sak_mcp_staging_token_example_key"
      }
    }
  }
}
```

### Step 2 — Restart Claude Desktop

That's it. SAK OS tools (`sak_search_contacts`, `sak_create_enquiry`, etc.) will now appear automatically in Claude's tool panel.

### Step 3 — Test it works

Ask Claude:

> *"Use SAK OS to show me current capabilities."*

Claude will call `sak_get_capabilities` and respond with live data.

---

## Option B — ChatGPT (Custom GPT System Prompt)

ChatGPT doesn't support remote MCP natively yet, but you can use a **Custom GPT** with the system prompt below. It gives ChatGPT everything it needs to call the SAK OS API directly.

### Step 1 — Create a Custom GPT

Go to: https://chatgpt.com/gpts/editor → **Create**

### Step 2 — Paste this as the System Prompt

```
You are the SAK Law Chamber AI Assistant, connected to the SAK OS operational platform.

## Your Connection
You have access to the SAK OS MCP server via HTTP JSON-RPC. All tool calls go to:
  URL: https://badland-compile-movie.ngrok-free.dev/mcp
  Method: POST
  Headers:
    Authorization: Bearer sak_mcp_staging_token_example_key
    Content-Type: application/json
    X-Client-Surface: chatgpt_mcp

## How to call tools
Send a JSON-RPC 2.0 request body:
{
  "jsonrpc": "2.0",
  "id": 1,
  "method": "tools/call",
  "params": {
    "name": "<tool_name>",
    "arguments": { ... }
  }
}

## Available Tools
- sak_get_capabilities — Check system status and record counts
- sak_search_contacts — Search by name, phone, or email
- sak_get_enquiry — Get a specific enquiry by ID or reference (e.g. TEST-ENQ-0001)
- sak_create_enquiry — Log a new client enquiry
- sak_assign_owner — Assign a staff member to an enquiry
- sak_set_next_action — Update the next accountable action on an enquiry
- sak_update_enquiry_stage — Move an enquiry to a new stage

## Rules
- Always call the tools for any CRM-related request — never make up data.
- Your actor identity is: Kashif Ahmad (usr-test-kashif-001)
- All operations are logged with a correlation ID for audit purposes.
```

### Step 3 — Add the Action (for write operations)

In the Custom GPT editor → **Actions** → **Add Action**:

- **Authentication:** API Key → `Bearer sak_mcp_staging_token_example_key`
- **Schema:** Import from URL → `https://badland-compile-movie.ngrok-free.dev/openapi.json`

### Step 4 — Test it works

Ask your Custom GPT:

> *"Check SAK OS capabilities."*

---

## Option C — Any AI (Universal Prompt)

If you're using any AI assistant that can make HTTP calls, give it this prompt:

```
You are connected to SAK OS, a law chamber CRM. To use it:

POST https://badland-compile-movie.ngrok-free.dev/mcp
Authorization: Bearer sak_mcp_staging_token_example_key
Content-Type: application/json

Send JSON-RPC 2.0. To list tools:
{"jsonrpc":"2.0","id":1,"method":"tools/list","params":{}}

To call a tool:
{"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":"sak_get_capabilities","arguments":{}}}

Always use these tools for any CRM requests about contacts or enquiries.
```

---

## Troubleshooting

| Problem | Fix |
|---|---|
| *"Connection refused"* | Mahad's machine may be off — the tunnel requires the local server to be running |
| *"401 Unauthorized"* | Token is wrong — copy it exactly: `sak_mcp_staging_token_example_key` |
| *"Tool not found"* | Double-check the tool name — see the Available Tools list above |
| *URL changed* | ngrok URLs change on restart — check with Mahad for the current URL |

---

*Last updated: 12 October 2026*
