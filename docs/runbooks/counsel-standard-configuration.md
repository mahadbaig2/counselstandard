# Counsel Standard environment configuration

This is an implementation guide, not evidence of a deployed commercial service. The repository contains Vercel/Render/Neon staging scaffolding and inherited Supabase paths. Decide and verify one production identity, data and migration architecture before onboarding firms. Use fictional data while the firm boundary remains incomplete.

## Local

Run `npm run setup` and `npm run dev:all`. Generated `.env` is ignored. Local mode uses fictional SQLite fixtures. Keep external sending, provider synchronization and hosted auth off by default. See [local development](local-development.md).

## Dedicated staging path

1. Create an isolated Neon project/database. Supply the direct, TLS-verified connection as Render's `DATABASE_URL`. Review versioned SQL and the migration runner before applying. A fresh database is recommended while inherited schema/provider paths are being consolidated.
2. Deploy `render.yaml` as an isolated staging API. Configure the Neon Auth origin as a private environment variable for the fictional demo, not a hard-coded repository value. Leave Meta/Composio jobs and real client data disabled.
3. Deploy the Next.js frontend on Vercel with server-only `API_BASE_URL` pointing to the Render HTTPS origin. Verify direct and proxied health against the same database.
4. If testing Neon Auth, configure trusted Vercel origin and `NEON_AUTH_BASE_URL` and `NEON_AUTH_COOKIE_SECRET` in Vercel. Confirm email verification and the disposable demo behavior. These accounts do not grant access to real firm records.
5. Add separate Meta/Composio credentials only after the tenant gate, provider review and per-firm consent paths have passed. Configure and test webhooks, scopes, revocation and resource selection. Do not reuse a previous pilot's OAuth clients or numbers.

A free/sleeping Render instance is unsuitable for continuous provider jobs. Choose an always-on worker/service before enabling production webhooks. Maintain separate production secrets, backups, monitoring, support and billing. See [operations](operations.md) and [PRD](../../PRD.md).
