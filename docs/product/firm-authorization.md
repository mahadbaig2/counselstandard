# Firm authorization status

The current code is an intermediate step toward the tenant boundary in [PRD.md](../../PRD.md). A firm-membership migration and context endpoint exist. The selected membership can determine a role and revoked membership is checked on request. This does not yet make the CRM multi-tenant.

## Firm settings API

The selected-firm settings endpoint supports a display name, country, locale, time zone and currency. Its lookup checks the authenticated membership. Writes require the membership role to carry the explicit firm:settings:write capability and the version from the last read. Every successful write records the firm, actor, and before and after settings in a dedicated audit table. Suspended firms are hidden from firm discovery and return the same 404 as an inaccessible firm.

The capability is opt-in. Existing roles receive no automatic grant. The disposable demo continues using its existing routes. Customer onboarding and a settings UI are separate acceptance gates.

The additive migration supplies UTC, en, and version 1 for existing firms. Take a database backup before a hosted rollout and deploy the migration before the API. For application rollback, redeploy the prior application and retain the additive schema so audit history survives.

## Remaining boundaries

- Contacts, enquiries, metrics, attachments and audit in the CRM routes/services still use inherited shared access patterns. Every row and query needs firm ownership.
- Provider account selection, incoming events and worker claims still rely on deployment-level configuration. No second firm should connect a real provider yet.
- Approved knowledge, vectors, assistant tools and MCP need firm and document entitlement checks.
- A Neon Auth self-service account currently opens a disposable fictional SQLite workspace in staging. It is not a persistent customer account. Existing Supabase staff authentication and OAuth paths remain in code and must be reconciled before production. The inherited scripted assistant endpoint is disabled because its responses used fixed demo scenarios.
- The initial firm migration is one step. Schema backfill, constraints, RLS, migration rollback and two-firm isolation need acceptance evidence.

## Verification required

Use two firms with overlapping contact identifiers. Test reads, mutations, list/filter, file access, vector search, queues, webhooks, provider connections, audit, exports, user removal and workspace switching. An unknown firm and a firm outside membership must not disclose records or firm existence. The public demo and any external sending remain isolated or disabled until these tests pass.

## Local verification, 30 November 2026

The API regression test covers different roles for the same staff member across two firms, outsider denial, invalid input, stale writes, audit, and suspension. The migration chain passed on embedded PostgreSQL with a pre-existing fictional organization, and the audit table denied direct access to browser database roles. The API suite moved from 203 to 204 passing tests. The same two Asana intake tests and one WhatsApp filing test failed on both runs.
