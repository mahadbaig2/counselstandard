# Counsel Standard operations

This runbook describes required controls as the SaaS is built. Current staging scaffolding and fictional demo workspaces are not accepted production operations.

## Before customer traffic

- Verify tenant isolation through API, worker, webhook, search, vectors, exports and files.
- Configure production secrets, TLS, backups, restore test, monitoring, support ownership and an incident channel.
- Confirm Meta and Composio app review, scopes, per-firm consent, business numbers/resources and revocation.
- Keep production separate from staging; disable fixture seeding and avoid demo-only SQLite storage for real firms.
- Set subscription entitlements, usage ceilings and support commitments before charging.

## Daily checks

Check API and worker health, provider authorization expiry, webhook rejects, queue age, retries/dead letters, failed/unknown sends, cost spikes and backup status. A provider timeout requires reconciliation before retrying an external write. Acknowledging an incident does not mark affected client work completed.

## Failure and access response

Stop new external actions for an affected connector, preserve event and audit IDs, identify the tenant and scope, reconcile provider state, and replay only idempotent work. Revoke a compromised account/token promptly and inspect queued jobs. Vendor support access to content must be time-bound, customer-authorized and audited. Practice restore and deployment rollback in an isolated environment.

Record the owner, incident timeline, affected firms, actions and customer communication in a controlled system outside the public repository. See [PRD](../../PRD.md) for targets and acceptance.
