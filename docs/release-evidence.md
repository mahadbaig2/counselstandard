# Counsel Standard — Release Evidence Log

This log records verified code paths, automated test runs, and pending external/live verification gates per [PRD.md](../PRD.md) §12. Mocked tests verify code paths only and are **never** treated as live provider or production verification.

## Milestone Verification Log

| Milestone | Scope | Date | API Tests | Frontend Gate | Commit | Notes |
| --- | --- | --- | --- | --- | --- | --- |
| Baseline | Pre-execution baseline | 2026-11-30 | 210 passed | — | `38f0549` | Initial firm-scoped workspace preview |
| M1 | Roles, suspension, firm settings, services, versioned templates | 2026-11-30 | 212 passed | `lint`, `typecheck`, `build` passed | `4baaa87` | Mocked Neon Auth session; local SQLite |
| M2 | Organisations, contact normalization/duplicates/merges, enquiry lifecycle/timeline, matter evidence | 2026-11-30 | 214 passed | `lint`, `typecheck`, `build` passed | `a25d417` | Mocked Neon Auth session; local SQLite |
| M3 | Firm JSON export, supervised CSV dry-run/commit import, workspace closure requests | 2026-11-30 | 215 passed | `lint`, `typecheck`, `build` passed | `fc057ee` | Mocked Neon Auth session; local SQLite |
| M4 | Durable jobs, Fernet credential encryption, connection/grant blocking, intake failure alerts, email notifications | 2026-11-30 | 218 passed | `lint`, `typecheck`, `build` passed | `1741035` | Mocked email provider; local SQLite |
| M5 | Tenant-scoped WhatsApp onboarding, signed webhook routing, shared inbox, send policy, timeout reconcile, disconnect | 2026-11-30 | 219 passed | `lint`, `typecheck`, `build` passed | `719c94d` | Mocked Meta Graph API; local SQLite |
| M6 | Per-firm Composio Asana & SharePoint OAuth, verified resource grants, health, revocation, reconciliation | 2026-11-30 | 221 passed | `lint`, `typecheck`, `build` passed | `fe40db8` | Mocked Composio REST API; local SQLite |
| M7 | Multi-format documents (magic bytes, scanning, versioning, extraction), firm-scoped retrieval, AI Q&A/summaries, budget & outage controls | 2026-11-30 | 223 passed | `lint`, `typecheck`, `build` passed | `36750bc` | Mocked LLM (`draft_with_model`) & scanner; local SQLite |
| M8 | Overview response/health metrics, invoiced pilot entitlements, time-boxed support grants, operator diagnostics | 2026-11-30 | 224 passed | `lint`, `typecheck`, `build` passed | `10655bb` | Invoiced pilot model (`OPERATOR_API_TOKEN`); local SQLite |
| M9 | Legacy pilot stack containment (`LEGACY_PILOT_ENABLED`), deployment & architecture docs | 2026-11-30 | 225 passed | `lint`, `typecheck`, `build` passed | `9827533` | Legacy routes return 404 when disabled |
| M10 | Cross-tenant/revoked/suspended isolation matrix, threat model, ops runbooks, README/TASKS/evidence sync | 2026-11-30 | 226 passed | `lint`, `typecheck`, `build` passed | M10 | Postgres RLS (`psql`/`docker` absent) & Playwright Chromium (`npx playwright install`) pending |

## Requirement Evidence Matrix

| Requirement | Status | Automated Coverage | Live / Staging Verification | Known Limits / Manual Dependencies |
| --- | --- | --- | --- | --- |
| TEN-01 (Memberships, roles, suspension, workspace selection) | Implemented | `tests/test_workspace_config.py`, `tests/test_workspace_registration.py`, `tests/test_workspace_isolation_matrix.py` | Pending staging & two-firm check | Production Neon Auth & Postgres RLS rehearsal pending |
| TEN-02 / TEN-03 (Strict tenant scoping across CRM, search, jobs, vectors, files) | Implemented | `tests/test_workspace_isolation_matrix.py`, `tests/test_workspace_documents_ai.py` | Pending staging Postgres RLS execution | Local host has no `psql`/`docker` on PATH for local Postgres RLS run |
| TEN-04 (Per-firm encrypted secrets & credentials) | Implemented | `tests/test_workspace_jobs.py` (`apps/api/core/secrets.py`) | Pending Render env secret provisioning | Requires `PROVIDER_ENCRYPTION_KEY` in production |
| TEN-05 / TEN-06 (Legacy pilot containment, exports, closure requests) | Implemented | `tests/test_workspace_config.py`, `tests/test_workspace_data_ops.py` | Pending staging | Closure records request without auto-delete |
| ORG-01 (Firm settings, locale, timezone, business hours, permissions) | Implemented | `tests/test_workspace_config.py`, `tests/test_firm_settings.py` | Pending staging | Domain/firm verification depends on target market |
| ORG-02 (Services, versioned templates) | Implemented | `tests/test_workspace_config.py` | Pending staging | — |
| ORG-03 / ORG-04 (Team invitations, revocation, data export/import/closure) | Implemented | `tests/test_workspace_registration.py`, `tests/test_workspace_data_ops.py` | Pending staging | — |
| CRM-01 (Contacts, organisations, normalization, consent, duplicate/merge review) | Implemented | `tests/test_workspace_crm_completion.py`, `tests/test_workspace_registration.py` | Pending staging | — |
| CRM-02/03/04 (Enquiry fields/transitions/timeline, queues, matter handoff & evidence) | Implemented | `tests/test_workspace_crm_completion.py`, `tests/test_workspace_registration.py` | Pending staging | WhatsApp enquiry creation added in M5 |
| WEB-01 / WEB-02 (Scoped website intake, dedup, cap, failure alerts, opt-in email) | Implemented | `tests/test_workspace_jobs.py`, `tests/test_workspace_registration.py` | Pending staging | Email delivery mocked (`send_email`) |
| WA-01..06 / AI-05 (Meta onboarding, per-firm routing, signed webhooks, inbox, 24h/template policy, timeout/reconcile, auto-ack) | Implemented | `tests/test_workspace_whatsapp.py` | Pending Meta app review & two live numbers | Mocked Meta Graph API (`providers/meta.py`) |
| INT-01..05 (Per-firm Composio Asana & SharePoint, resource grants, health, revocation, reconciliation) | Implemented | `tests/test_workspace_integrations.py` | Pending live Composio auth configs & firm accounts | Mocked Composio REST API (`providers/composio.py`); static check ensures zero global pilot IDs |
| DOC-01..03 (Multi-format documents, magic-byte validation, scanning, versioning, extraction, approved knowledge) | Implemented | `tests/test_workspace_documents_ai.py`, `tests/test_workspace_registration.py` | Pending staging & live malware scanner | Non-txt scanning stays `pending` without `SCANNER_URL` |
| AI-01..04 / AI-07 (Follow-up drafts, Q&A, summaries, untrusted delimiters, injection defense, budget, outage fallback) | Implemented | `tests/test_workspace_documents_ai.py`, `tests/test_workspace_registration.py` | Pending staging | Mocked LLM (`draft_with_model`) |
| OPS-01..03 (Overview metrics, invoiced pilot entitlements, suspended read-only, time-boxed support grants) | Implemented | `tests/test_workspace_ops_billing.py` | Pending staging & live billing/support ownership | Uses `OPERATOR_API_TOKEN` & `SUPPORT_EMAIL` |
| SEC-01..05 (Threat model, isolation matrix, webhook/OAuth checks, secret encryption, operator audit) | Implemented | `tests/test_workspace_isolation_matrix.py`, `tests/test_workspace_whatsapp.py`, `tests/test_workspace_integrations.py` | Pending live penetration/staging check | Threat model in `docs/threat-model.md` |
| REL-01..05 (Durable jobs, backup/restore/incident/monitoring runbooks, support diagnostics) | Implemented | `tests/test_workspace_jobs.py`, `tests/test_workspace_ops_billing.py` | Pending staging restore rehearsal & Playwright Chromium | Runbooks in `docs/runbooks/`; `tests/ui/workspaces-a11y.spec.ts` awaits `npx playwright install` |
