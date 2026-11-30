# Monitoring and Alerting Runbook

**Owner:** _[Assign Reliability / Ops Owner before launch]_

## 1. Health & Readiness Endpoints
- **API Health:** `GET /health` (checks database connectivity). Configure Render health check path to `/health`.
- **Firm Overview Telemetry:** `GET /api/workspaces/{org}/overview` exposes per-firm `median_first_response_seconds`, `unanswered_conversations`, `provider_health`, and `job_backlog`.

## 2. Key Operational Signals to Alert On
- **API 5xx rate & latency:** Alert on sustained 5xx responses or `> 2s` p95 latency on `/api/workspaces/*` and `/api/webhooks/meta/workspace`.
- **Dead-lettered jobs:** Monitor `workspace_jobs` with `status = 'dead_letter'` (visible in `/operations` UI and `GET /api/workspaces/{org}/operations/jobs`).
- **Website intake failures:** Monitor `intake_failed` alerts generated on invalid tokens, malformed payloads, or daily cap hits.
- **Provider disconnects / errors:** Monitor `workspace_provider_connections` with `status != 'connected'` or `last_error` populated.
- **WhatsApp timeout reconciliation:** Verify `workspace_whatsapp_jobs` marks stale outbound messages (`sending` past timeout) as `failed` and allows staff retry.
- **AI budget & outage responses:** Monitor `503` responses from `/ai/*` (model outage) and `429`/`402` budget caps on `WorkspaceAgentRun`.

## 3. Operator Checks
- Use `GET /api/operator/workspaces/{org}/diagnostics` (requires `OPERATOR_API_TOKEN` + active firm `WorkspaceSupportGrant`) to inspect job counts, provider connection health, and subscription usage without exposing raw client message bodies.
