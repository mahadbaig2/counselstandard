# Claude and ChatGPT AI Connector Specifications & Readiness

**Status:** Milestone P00 Specification & Connection Readiness Tracker  
**Date:** 12 October 2026  
**Author:** Mahad  

---

## 1. Overview
SAK OS requires shared, authenticated AI access for management (specifically Kashif Ahmad) via both **Claude Desktop** and **ChatGPT**. Both clients connect to the SAK OS Remote MCP service (`apps/mcp`), which delegates directly to the core business services. Neither client interacts with raw SQL or unauthenticated endpoints.

---

## 2. Remote MCP Connector Architecture

```
+------------------------------------+        +------------------------------------+
|           Claude Desktop           |        |              ChatGPT               |
|  (Custom Remote MCP Connector)     |        |   (Custom Action / MCP Bridge)     |
+-----------------+------------------+        +-----------------+------------------+
                  |                                             |
                  | Bearer Token (HTTP/SSE)                     | Bearer Token (HTTPS)
                  v                                             v
        +-------------------------------------------------------------+
        |                 SAK OS Remote MCP Gateway                   |
        |              `apps/mcp` (Port 8000 / mcp)                   |
        +-------------------------------------------------------------+
                                      |
                         Internal Business Operations
                                      |
                                      v
        +-------------------------------------------------------------+
        |            SAK OS Backend Services & Database               |
        |      (Shared validation, Permissions, Audit Logging)        |
        +-------------------------------------------------------------+
```

---

## 3. Client Specifications

### 3.1 Claude Desktop Custom Remote Connector
- **Connection Protocol:** Model Context Protocol (MCP) over Stream / Server-Sent Events (SSE) or HTTP POST endpoint.
- **Reference Documentation:** https://support.claude.com/en/articles/11175166-get-started-with-custom-connectors-using-remote-mcp
- **Configuration Format:**
  ```json
  {
    "mcpServers": {
      "sak-os": {
        "url": "https://<sak-os-staging-host>/mcp",
        "headers": {
          "Authorization": "Bearer <MCP_AUTH_TOKEN>"
        }
      }
    }
  }
  ```
- **Requirements for Milestone Acceptance:**
  - Capability handshake (`initialize`) must authenticate the user.
  - Tool list discovery (`tools/list`) returns only authorized tools.
  - Tool execution (`tools/call`) derives actor identity from token, logs correlation ID and audit entry, and applies scope enforcement.

### 3.2 ChatGPT Custom Connector / Action
- **Connection Protocol:** OpenAI Custom GPT / Actions with OpenAPI specification matching the MCP tool endpoints, or native custom MCP bridge.
- **Reference Documentation:** https://developers.openai.com/api/docs/guides/custom-mcp-server
- **Authentication Method:** API Key / Bearer Token in Authorization header.
- **Requirements for Milestone Acceptance:**
  - Authentication verified on invocation.
  - Read and write operations confirmed against the same underlying database.
  - Unauthenticated requests rejected with 401 Unauthorized.

---

## 4. Connection & Capability Tracking

| Client | Connection Route | Auth Type | Read Status | Write Status | Verification Date | Notes / Blockers |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **Claude Desktop** | Remote MCP (`/mcp`) | Bearer Token | Pending Manual Check | Pending Manual Check | 2026-10-12 | Requires Kashif's Claude Desktop workspace config review (P00-M02) |
| **ChatGPT** | Custom Connector (`/mcp` / OpenAPI) | Bearer Token | Pending Manual Check | Pending Manual Check | 2026-10-12 | Requires OpenAI custom action configuration review (P00-M02) |

---

## 5. Verification Rules
1. A protocol test passing in CI or local unit tests proves **server protocol compliance**, not end-to-end client connectivity.
2. Both Claude and ChatGPT must be tested with distinct read and write journeys in Milestone P01.
3. If an account or workspace credential is not yet configured, the connection remains marked as **BLOCKED**, not passed.
