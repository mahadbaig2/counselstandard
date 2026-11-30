# Backup and Restore Runbook

**Owner:** _[Assign Infrastructure / Ops Owner before launch]_  
**Systems:** Neon PostgreSQL (primary data store), Render FastAPI API, Vercel Next.js frontend.

## 1. Automated Backups
- **Neon PostgreSQL:** Point-in-Time Recovery (PITR) / branch snapshots enabled on the Neon production project. Confirm retention window matches the agreed customer retention policy before onboarding live firms.
- **Provider Tokens & Secrets:** Encrypted at rest in `workspace_provider_connections` using `PROVIDER_ENCRYPTION_KEY`. Store `PROVIDER_ENCRYPTION_KEY`, `SECRET_KEY`, and `OPERATOR_API_TOKEN` in the deployment secret manager (Render/Vercel) — restoring the database without `PROVIDER_ENCRYPTION_KEY` renders stored provider tokens unreadable.

## 2. Restore Procedure (Staging Rehearsal & Production Recovery)
1. **Create an isolated Neon restore branch** at the target timestamp (before the incident/corruption).
2. **Verify schema & migrations:** Run `python -m apps.api.db.migrate_neon --check` against the restored branch URL.
3. **Verify tenant isolation:** Run a read-only check setting `SET LOCAL counsel.organization_id = '<firm_b_id>'` and confirming zero rows are returned from Firm A.
4. **Cutover:** Update `DATABASE_URL` in Render to the verified Neon branch endpoint and restart the API service.
5. **Post-restore verification:** Check `/health`, confirm background job worker resumes without replaying already-completed idempotency keys, and inspect `GET /api/workspaces/{org}/operations/jobs` for any `dead_letter` items.

## 3. Rehearsal Cadence
- Perform a full Neon branch restore rehearsal before the two-firm pilot sign-off and quarterly thereafter. Record date and outcome in `docs/release-evidence.md`.
