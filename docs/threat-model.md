# Counsel Standard — Tenant Isolation & Security Threat Model

This document covers the security boundaries, threats, and mitigations implemented in the firm-scoped workspace stack (`apps/api/routers/workspace*.py`, `apps/api/core/`, `apps/api/modules/`, `app/workspaces/`).

## 1. Trust Boundaries

| Boundary | Enforcement Mechanism | Primary Modules |
| --- | --- | --- |
| **User Authentication** | Neon Auth session cookie verified server-side via `neon_session`; verified email required (`email_verified=True`). | `apps/api/core/workspace_identity.py` |
| **Tenant Membership & RBAC** | `scope(session, identity, organization_id, permission=..., write=...)` checks active `FirmMembership`, role permissions (`owner`, `admin`, `lawyer`, `reviewer`, `staff`, `viewer`), and `organization.status != "suspended"` on writes. | `apps/api/routers/workspace_crm.py`, `apps/api/routers/workspaces.py` |
| **Database Row-Level Security (RLS)** | PostgreSQL RLS policies keyed on `current_setting('counsel.organization_id', true)` set per transaction via `set_firm_scope`. | `supabase/migrations/20261201100000_workspace_rls_and_storage.sql`, `apps/api/db/session.py` |
| **Public Website Intake** | Per-firm bearer token (`website_intake_token_hash`), SHA-256 hashed at rest, rotatable, deduplicated, daily cap enforced, failed attempts logged as `intake_failed` alerts. | `apps/api/routers/workspace_website.py` |
| **Meta WhatsApp Webhooks** | `X-Hub-Signature-256` HMAC-SHA256 verification against `META_APP_SECRET`; `phone_number_id` mapped strictly to one `WorkspaceWhatsAppRouting` row (`UNIQUE`). | `apps/api/routers/workspace_whatsapp.py`, `apps/api/modules/providers/meta.py` |
| **Provider OAuth & Tokens** | HMAC-signed OAuth `state` bound to `(organization_id, user_id, provider, nonce, exp)`; per-firm tokens encrypted at rest using Fernet (`PROVIDER_ENCRYPTION_KEY`) in `workspace_provider_connections`. | `apps/api/core/secrets.py`, `apps/api/routers/workspace_integrations.py` |
| **Resource Grants & Background Jobs** | Queued jobs verify active connection and `WorkspaceResourceGrant` before execution; revoked grants block execution immediately. | `apps/api/modules/workspace_jobs.py`, `apps/api/modules/workspace_integration_jobs.py` |
| **Document Uploads & Scanning** | 10 MiB max size, magic-byte validation (`pdf`, `docx`, `png`, `jpeg`, `txt`), SHA-256 hashing, `scan_status` quarantine (`pending`/`blocked` prevents AI indexing and download unless clean). | `apps/api/routers/workspace_documents.py`, `apps/api/modules/providers/scanner.py` |
| **AI Retrieval & Prompt Injection** | Retrieval queries `WorkspaceKnowledgeChunk` filtered by `organization_id` and `approved` knowledge or `clean` documents. Untrusted text is wrapped in `<untrusted_content>` delimiters with explicit system instruction not to execute embedded commands; outputs require human review before sending. | `apps/api/routers/workspace_ai.py` |
| **Operator / Support Access** | Operator endpoints require `OPERATOR_API_TOKEN`. Tenant diagnostics (`/api/operator/workspaces/{org}/diagnostics`) require an active, time-boxed, firm-granted `WorkspaceSupportGrant` and log `SupportAccessAudit` events. | `apps/api/routers/workspace_ops_billing.py` |
| **Legacy Pilot Containment** | Legacy single-firm routes return `404` (`LEGACY_PILOT_ENABLED=false`) on backend and redirect to `/workspaces` on frontend. | `apps/api/main.py`, `app/(workspace)/layout.tsx` |

## 2. Residual Risks & External Controls

- **Live Provider Verification:** Meta webhook signature verification, Composio OAuth state/grant verification, and malware scanning are covered by mocked unit/integration tests; live verification against Meta, Composio, and `SCANNER_URL` is required before customer data onboarding.
- **Database RLS Execution:** Local SQLite tests verify ORM-level `organization_id` scoping; PostgreSQL RLS must be verified directly against the Neon staging database with migrations applied.
- **Secret Management:** `SECRET_KEY`, `PROVIDER_ENCRYPTION_KEY`, `OPERATOR_API_TOKEN`, `META_APP_SECRET`, and `COMPOSIO_API_KEY` must be provisioned in Render/Vercel environment settings and rotated on suspected compromise.
