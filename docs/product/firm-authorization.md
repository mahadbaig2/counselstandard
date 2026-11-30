# Firm authorization status

The current code is an intermediate step toward the tenant boundary in [PRD.md](../../PRD.md). A firm-membership migration and context endpoint exist. The selected membership can determine a role and revoked membership is checked on request. This does not yet make the CRM multi-tenant.

## Remaining boundaries

- Contacts, enquiries, metrics, attachments and audit in the CRM routes/services still use inherited shared access patterns. Every row and query needs firm ownership.
- Provider account selection, incoming events and worker claims still rely on deployment-level configuration. No second firm should connect a real provider yet.
- Approved knowledge, vectors, assistant tools and MCP need firm and document entitlement checks.
- A Neon Auth self-service account currently opens a disposable fictional SQLite workspace in staging. It is not a persistent customer account. Existing Supabase staff authentication and OAuth paths remain in code and must be reconciled before production. The inherited scripted assistant endpoint is disabled because its responses used fixed demo scenarios.
- The initial firm migration is one step. Schema backfill, constraints, RLS, migration rollback and two-firm isolation need acceptance evidence.

## Verification required

Use two firms with overlapping contact identifiers. Test reads, mutations, list/filter, file access, vector search, queues, webhooks, provider connections, audit, exports, user removal and workspace switching. An unknown firm and a firm outside membership must not disclose records or firm existence. The public demo and any external sending remain isolated or disabled until these tests pass.
