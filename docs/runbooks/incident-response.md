# Incident Response Runbook

**Owner:** _[Assign Security / On-Call Owner before launch]_  
**Support Contact:** Configured via `SUPPORT_EMAIL`.

## 1. Severity Classification
- **SEV-1 (Critical):** Cross-tenant data exposure, leaked `SECRET_KEY`/`PROVIDER_ENCRYPTION_KEY`/`META_APP_SECRET`, or unauthorized access to confidential client records.
- **SEV-2 (High):** Production API/database outage, Meta webhook processing failure, or background job backlog affecting all firms.
- **SEV-3 (Medium):** Single-firm integration disconnect, expired Composio OAuth grant, or isolated `intake_failed` / `dead_letter` job.

## 2. Immediate Containment Actions
- **Suspected Compromised Firm / Account:** Suspend the workspace via `PATCH /api/workspaces/{org}/suspension` (`suspended: true`, requires owner or operator action) to block all mutating API calls immediately while preserving audit logs.
- **Suspected Compromised Provider Connection:** Disconnect the provider (`POST /api/workspaces/{org}/integrations/{provider}/disconnect` or WhatsApp disconnect) and revoke active `WorkspaceResourceGrant` entries.
- **Suspected Token / Key Leak:** Rotate `PROVIDER_ENCRYPTION_KEY` (re-encrypt or reconnect firm tokens), `META_APP_SECRET`, `COMPOSIO_API_KEY`, `OPERATOR_API_TOKEN`, or `website_intake_token_hash` (per-firm token rotation).
- **AI / Model Outage:** Verify AI endpoints return HTTP `503` cleanly without falling back to unreviewed templates or fabricated drafts.

## 3. Customer-Approved Diagnostics
- Operator diagnostics (`/api/operator/workspaces/{org}/diagnostics`) are blocked unless the firm owner/admin creates an explicit time-boxed `WorkspaceSupportGrant` (`POST /api/workspaces/{org}/support-grants`).
- Every diagnostic read is recorded in `support_access_audits`.

## 4. Post-Incident Review
- Preserve `firm_settings_audits`, `workspace_provider_events`, `workspace_jobs`, and `support_access_audits`.
- Document root cause, affected firms, remediation, and regression tests before closing the incident.
