# Counsel Standard firm authorization

Counsel Standard is a CRM for law firms. The current checkout still runs the inherited single-firm CRM. The first tenant boundary resolves a staff member's role for an explicitly selected firm.

- Settings lists a staff member's firm memberships through `GET /api/firms`. The pilot CRM still uses its original workspace.
- `GET /api/firms/{organization_id}/context` validates the running staff session, onboarding and the requested firm's membership. Membership determines the role returned for the firm. Revocation is checked on each request. Unknown firms and firms outside the user's memberships return the same response.
- The initial migration assigns existing live staff to a designated legacy firm and copies their current roles. A fresh database starts without memberships. New local fixture users get explicit fictional memberships. Existing local demo databases can be replaced with a fresh, disposable fixture database for this test.
- Apply the Postgres migration before deploying this API version. On a restored pilot copy, verify that every existing live staff user has a legacy membership, that copied roles match, and that public API roles cannot select the table. The migration is transactional. To roll back, first revert the application and then export and remove the membership table if no later feature depends on it. Keep the legacy organization row if any later data references it.

## Remaining tenant boundaries

- CRM enquiries, contacts, metrics, attachments and audit still rely on pilot-wide access in `apps/api/routers/crm.py` and `apps/api/modules/crm_service.py`. Extend tenant keys through those tables and shared business queries before onboarding firms.
- Provider account lookup, incoming events and worker claims in `apps/api/routers/integrations.py` and `apps/api/modules/intake_service.py` still assume one deployment's configuration.
- Knowledge retrieval and assistant tools under `apps/api/modules/vector_knowledge.py` and `apps/mcp/server.py` still need tenant-specific retrieval, grants and revocation.
- Historical runbooks, examples and integration settings contain pilot destinations or status claims. A Counsel Standard deployment needs its own config and a fresh acceptance run. Keep real data and provider credentials out of this checkout.

## Local verification

The unchanged API baseline at 75b35ba produced 216 passes and three failures, two in test_intake_sync.py and one in test_whatsapp_filing.py. The membership increment added a passing API test and reproduced those failures. The new Settings browser journey passed against local FastAPI and SQLite in Edge. Lint and typecheck passed with eight existing lint warnings. The Windows production build failed resolving the existing Roboto font through Turbopack. An embedded PostgreSQL check exercised the membership migration against empty and populated baseline schemas, including browser role grants. Full Supabase migration and hosted acceptance remain open.
