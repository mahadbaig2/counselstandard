# Counsel Standard configuration

The staging stack uses the Vercel frontend, Render API, and Neon PostgreSQL. The current CRM still uses the pilot's single-firm access rules. Use isolated fictional data during migration and staging verification.

## Local development

Run `npm run setup` and `npm run dev:all` to start the fictional demo. Keep generated secrets in the ignored `.env`. Next.js routes API requests to `http://127.0.0.1:8000` by default outside Vercel. Leave hosted authentication and provider settings blank unless testing a dedicated environment.

## Dedicated staging

1. Create a dedicated Neon project and a fresh database. Supply a direct Neon connection string as the Render Blueprint's `DATABASE_URL`. The Render startup command applies versioned CRM migrations under a transaction lock and uses verified TLS. Leave the Neon Data API off.
2. Deploy the repository's `render.yaml` in Render. It creates a Free staging web service, generates application secrets, leaves fixtures and provider jobs off, and checks `/health`. Free instances can sleep. Choose an always-on service before enabling continuous jobs.
3. In Vercel, use the Next.js preset and repository root. Set the server-side `API_BASE_URL` to the Render service's HTTPS origin in each intended environment, then deploy. Verify the direct Render `/health` and Vercel's proxied `/health` report the same connected PostgreSQL backend.
4. Staff sign-in still uses Supabase Auth. For an isolated staff demo, configure a dedicated Auth project and set `SUPABASE_URL`, `SUPABASE_PUBLISHABLE_KEY`, `SUPABASE_AUTH_DATABASE_URL`, and `APP_PUBLIC_URL` on Render. The separate database credential should have read access to the Auth session columns `id`, `user_id`, and `not_after`. Keep `SUPABASE_SECRET_KEY` on Render only if exercising staff provisioning. Set the Supabase Auth Site URL and allow the exact redirects ending in `/onboarding` and `/onboarding?recovery=1`.
5. Leave MCP OAuth and provider messaging off until their dedicated clients, accounts, scopes, and webhook routing are configured and verified. The inherited token hook and environment sync script still target the old pilot.

The inherited [pilot deployment runbook](deployment.md) records an earlier Supabase MCP credential exposure. Rotate or revoke that old credential in its owning account if rotation has not been confirmed.

## Platform documentation

- [Vercel project imports and Git deployments](https://vercel.com/docs/git)
- [Vercel environment variables](https://vercel.com/docs/environment-variables)
- [Vercel Function execution duration](https://vercel.com/docs/functions/configuring-functions/duration)
- [Supabase Auth Site URL and redirect configuration](https://supabase.com/docs/guides/auth/redirect-urls)