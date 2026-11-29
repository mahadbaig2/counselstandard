# Counsel Standard configuration

Use a dedicated Counsel Standard backend, Supabase project and frontend. The current CRM still uses the pilot's single-firm access rules. Use isolated fictional data during migration and staging verification.

## Local development

Run `npm run setup` and `npm run dev:all` to start the fictional demo. Keep generated secrets in the ignored `.env`. Next.js routes API requests to `http://127.0.0.1:8000` by default outside Vercel. Leave hosted authentication and provider settings blank unless testing a dedicated environment.

## Dedicated staging

1. Create a new Supabase project. Apply the versioned migrations on an empty database and verify browser database roles cannot read CRM tables. Set the backend's `DATABASE_URL`, `SUPABASE_URL` and `SUPABASE_PUBLISHABLE_KEY` from that project. Set `SUPABASE_SECRET_KEY` only on the backend if exercising staff provisioning.
2. Set `ENVIRONMENT=staging` and `SEED_FIXTURES=false` for the hosted backend. Supply new random `SECRET_KEY` and `MCP_AUTH_TOKEN` values. Set `APP_PUBLIC_URL` to the dedicated frontend's HTTPS origin, and configure that project's approved auth redirect URLs.
3. Set the Vercel project's server-side `API_BASE_URL` to the dedicated backend's HTTPS origin for each enabled deployment environment. Check the frontend proxy and backend `/health` return the same result. The inherited environment sync script still targets the historical pilot. Set values directly on the dedicated services.
4. Leave MCP OAuth unconfigured until you have configured an approved OAuth client and updated the inherited Supabase custom token hook to issue the dedicated `MCP_PUBLIC_URL` audience. The current migration's hook uses the historical pilot audience.
5. Leave provider and messaging switches disabled during staging. Live acceptance will need a dedicated Meta app and WhatsApp business number, a Composio project with authorized Asana and SharePoint accounts, firm-specific resource mappings, and provider-specific webhook verification.

The inherited [pilot deployment runbook](deployment.md) records an earlier Supabase MCP credential exposure. Rotate or revoke that old credential in its owning account if rotation has not been confirmed.
