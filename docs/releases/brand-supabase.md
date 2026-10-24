# Brand dashboard and Supabase deployment evidence

Scope: apply DESIGN.md to the P01 enquiry/contact workspace and connect Vercel → Railway → Supabase. This work does not accept P01 manual gates or implement later product milestones.

## Changes

- Plum/ivory tokens, self-hosted Newsreader and Inter, sidebar navigation, enquiry table, record details, source/audit history, responsive intake/contact/connection screens and a component reference.
- Backend-derived user permissions and service catalogue; disabled restricted writes, observable service failures, stale-record errors, retained intake input and stable retry keys.
- Railway Python Dockerfile and explicit build/health configuration, Vercel backend proxy including `/health`, pinned Python dependencies including asyncpg/python-dotenv, and verified PostgreSQL TLS/session-pool configuration.
- Versioned Supabase baseline and access/index migrations. Existing hosted data retained: three fictional users, two fictional contacts and one fictional enquiry.
- Credential header removed from tracked MCP configuration. Local authentication retained only in ignored configuration; provider-token rotation remains required because older Git history contains the credential.

## Validation

- `python -m pytest tests/ -q`: 29 passed; one upstream TestClient deprecation warning.
- `npm run lint`: passed.
- `npx tsc --noEmit`: passed.
- `npm run build`: passed, including `/` and `/design-system`.
- Browser journeys use an isolated local SQLite database and separate Next.js build directory. They verify intake/update persistence, activity provenance, restricted write controls, service-error versus empty states, real font loading, WCAG 2/2.1 AA checks and list/detail/form screenshots at 1440, 1280, 1024, 768 and 390px. A retry check verifies failed intake preserves its input and idempotency key.
- Supabase migrations applied and history verified: `20261013052956_crm_baseline` and `20261013053118_crm_access_and_indexes`.
- Supabase security advisors: previous public administrative-function warnings cleared. Nine informational no-policy findings remain intentional: the browser cannot access CRM tables directly; the Railway API is the access surface.
- Railway/Vercel CLIs authenticated. Vercel production/preview backend origin configured. Railway secrets generated securely and stored without publishing values; application mode `staging`, fixture seeding disabled.
- Direct PostgreSQL verification from the cloud task encountered a native network limitation. Database connectivity must be demonstrated by the deployed Railway process and its live API requests.

## Outstanding acceptance

Mahad's visual review, native 200% browser zoom, real Claude/ChatGPT read/write journeys and production staff authentication remain unaccepted. Current records and identity controls are a fictional pilot. Do not enter real client data or claim production identity isolation.

Live deployment results are recorded after GitHub publishes the tested commit. See `docs/runbooks/deployment.md` for configuration and smoke checks.

## Deployment diagnosis

The first Railway startup failed with `SSLCertVerificationError: self-signed certificate in certificate chain`. The application now trusts the official public Supabase database root CA for Supabase hosts, while retaining full certificate and hostname validation. Certificate expiry: 26 April 2031. SHA-256 certificate fingerprint: `807025AD50D4ED219D2C9C7D299C004F824EB00CF7F65AFEF607D07B72E6CAFA`.

Vercel blocked the first Git-triggered deployment because it could not associate the commit author with a Git account. The authenticated CLI deployment path is used for the current release. Future automatic Git deployments need the commit author linked to the team’s Git integration.
