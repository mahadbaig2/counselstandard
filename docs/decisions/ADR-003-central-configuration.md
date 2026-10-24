# ADR-003: One configuration contract across SAK OS services

Status: proposed design (2026-10-16). This document does not change deployed values or authorise a live messaging cutover.

## Goal and boundary

An operator should change a setting once in an approved configuration source, validate it, and deliberately roll it out to the services that need it. A local `.env` file is for local development only: Railway and Vercel do not read it after deployment. Configuration propagation therefore needs a deployment/synchronisation step. No API key or secret may be committed, printed in logs, sent to the browser, or copied into an unrelated service.

SAK OS has two deployed processes: the Next.js frontend on Vercel and the Python API/worker on Railway. The API uses Supabase PostgreSQL and Auth. The API is the sole owner of Meta, Composio, database, and privileged Supabase credentials. Vercel currently needs only the public Railway API origin for its proxy. Staff roles, account bindings, case stages, and client records are database state, not environment variables.

## Configuration contract

Define each setting once in a version-controlled **schema without values**. For each key, record its type, owning service, sensitivity, environment scope, required conditions, safe default, validation rule, and whether a restart or rebuild is required. Generate `.env.example`, operator documentation, and a no-secret validation report from that schema. Do not make the example file the source of deployed values.

Group keys by owner:

| Owner | Examples | Deployment destination |
| --- | --- | --- |
| Frontend proxy | `API_BASE_URL` | Vercel server/build environment |
| API identity | `APP_PUBLIC_URL`, `MCP_PUBLIC_URL`, `SUPABASE_URL`, `SUPABASE_PUBLISHABLE_KEY` | Railway API |
| API secrets | `SECRET_KEY`, `MCP_AUTH_TOKEN`, `SUPABASE_SECRET_KEY`, `DATABASE_URL` | Railway API secret values |
| Meta transport | app secret, verify token, phone-number ID, outbound access token, Graph API version, pilot allowlist | Railway API; direct Meta inbound and outbound |
| External work providers | Composio project key, connected-account IDs, webhook secret, Asana pilot IDs, SharePoint destination IDs | Railway API |
| Document extraction | Baidu OCR endpoint, app credentials, limits and timeouts | Railway API |
| Workflow controls | enablement flags, retry limits, intake SLA, reconciliation interval | Railway API |

Do not place a Railway-only credential in Vercel merely to make the two variable lists look identical. Browser-visible values must be an explicit, non-secret API response; `NEXT_PUBLIC_*` values are frozen into browser code at build time and must never hold secrets.

## Code structure

1. Keep a typed, validated Python settings object for the API and worker. Move direct `os.environ` reads from OAuth, staff provisioning, MCP, and provider modules behind it. Preserve the existing public function behaviour and test seams while migrating callers.
2. Give the Next.js proxy its own small typed configuration module. Read `API_BASE_URL` in one place and reject invalid origins at build/startup. Remove the embedded Railway fallback once every deployment environment has the value; fail clearly instead of silently pointing a preview at production.
3. Provide feature-specific settings sections for Meta, Asana, SharePoint, Composio, OCR, and workflow execution. Validate dependencies together: for example, enabling Meta inbound requires signature secret, verify token, phone ID and approved sender policy; enabling outbound additionally requires an access token. A disabled integration may have absent credentials.
4. Keep URLs and identifiers configurable, but not all operational data belongs in env. Staff, roles, enquiry ownership, approval decisions and client-specific provider links stay in PostgreSQL with audit history.
5. Build a configuration status endpoint for administrators that reports only readiness, active feature flags, environment and a non-sensitive configuration revision. Never return values, hashes of low-entropy secrets, or provider tokens.

## One-change rollout

Use one access-controlled secret/configuration source per environment as the authoritative value store. A release command or CI job reads it, validates the full contract, and projects only the required keys into Railway and Vercel. The source can be selected separately; the repository must not assume that a developer's untracked `.env` is authoritative for production.

The rollout must be staged: validate presence/types and cross-service URLs; show a redacted diff of names and target services; update inactive/preview targets first; deploy or restart as required; run health and sign-in/proxy/webhook smoke checks; then promote production. Stop and retain the previous deployment if a gate fails. Record the configuration revision and rollout result without recording secret values. Changing a secret may also require updating Meta, Supabase or another provider: environment sync cannot rotate a provider-side credential by itself.

Railway and Vercel must use environment-specific values. A single change to `API_BASE_URL` affects Vercel routing and needs a new Vercel deployment because the current Next rewrite is built from that value. A Railway-only Meta or OCR setting should not redeploy the frontend. Prefer a stable public API hostname to avoid changing the proxy when Railway's internal deployment changes.

## Migration order

1. Inventory every current environment read and hard-coded endpoint; classify each value and record current variable **names/presence only** from the deployed services. Do not export or display secret values.
2. Add the schema and validation command, with tests for missing dependencies, malformed URLs, accidental secret exposure, and staging/production separation.
3. Centralise API reads module by module. Keep old variable names as temporary aliases where needed, with a deprecation report; remove aliases only after both deployed environments are migrated.
4. Centralise the Next proxy setting and remove its production fallback after `API_BASE_URL` is verified in Vercel production and preview.
5. Add the selected authoritative store and controlled sync pipeline; test it against staging/preview before any production credential rotation.
6. Add direct Meta outbound and Baidu OCR settings behind disabled flags. Migrate the n8n/ngrok flows only after synthetic and live acceptance checks; preserve the existing callback until the new path is proven.

## Acceptance checks

- A single approved value change reaches exactly the intended service(s), with no value printed or browser-exposed.
- Invalid or incomplete configuration stops deployment before production traffic is switched.
- Vercel proxy, Railway health, staff sign-in, Meta webhook verification and approved test-project integration checks pass after rollout.
- Prior deployments and configuration revisions remain available for recovery.
- No live Asana project, SharePoint library or WhatsApp number changes during configuration refactoring.
