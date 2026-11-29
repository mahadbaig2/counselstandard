# Historical SAK OS deployment

For a fresh environment, see the [Counsel Standard configuration guide](counsel-standard-configuration.md). The following instructions describe the previous pilot environment.

The Next.js frontend runs on Vercel. FastAPI runs as a persistent Railway service and connects to Supabase PostgreSQL. The browser accesses CRM records through the FastAPI API; it does not query Supabase’s Data API directly.

## Vercel

Use the existing `sak-law-chamber/sak-os` project, with repository root `.` and the Next.js framework preset. Set `API_BASE_URL=https://sakos-production.up.railway.app` for production and preview builds. The value is an origin, without a path, query, credentials or trailing slash. Local development uses the backend on port 8000.

`next.config.ts` forwards `/api/*`, `/mcp/*` and `/health` to this origin. The Railway URL is also the default when Vercel is detected. No database password, application secret or privileged Supabase key belongs in a `NEXT_PUBLIC_*` variable.

### CLI and Codex setup

Follow [Vercel's agent setup guide](https://vercel.com/get-started.md) for machine
setup. This Windows workstation has Vercel CLI 64.0.2, authenticated as
`fdo-001@euvisacentre.com`, and the Vercel Codex plugin 0.54.1 installed globally.
The shared MCP endpoint `https://mcp.vercel.com` is configured in the user's
`~/.codex/config.toml` with OAuth. On 14 October 2026, its documentation search,
team listing, project deployment listing and domain listing succeeded.

From the repository root, these commands verify the target and inspect the
prospective deployment without uploading files or creating a deployment:

```sh
vercel whoami
vercel project inspect --non-interactive
vercel deploy --dry --json
```

On a new checkout, explicitly link the existing project first:

```sh
vercel link --yes --scope sak-law-chamber --project sak-os
```

The expected project ID is `prj_dzAdlGwQHLTLCgsERF2XyA0qVaYL` and team ID is
`team_fENKdEvthycFguKszvMcDzFt`. `.vercel/project.json` stores the local link.
Linking may also create `.env.local` with a short-lived `VERCEL_OIDC_TOKEN`;
both paths are ignored by Git and deployment uploads. Keep the local
`API_BASE_URL` pointed at the local backend when developing with
`npm run dev:all`. Use `vercel.cmd` in PowerShell if script execution policy
blocks the `vercel.ps1` wrapper.

The setup dry run detected Next.js and excluded local environment files,
credentials, Python environments and SQLite databases. It does not verify a
remote build or publish the current checkout. For an intentional preview
deployment, use `vercel deploy`; use `vercel deploy --prod` only when intending
to update the live frontend.

### Git author errors

Two older GitHub-triggered deployments were blocked before building because
Vercel could not find a Git account for the commit author. Both commits used
`fdo-001@euvisacentre.com`; newer deployments, including `92b80ac`, reached
`READY`. GitHub's commit API returned no linked author for the blocked
`b58ab1f` commit, while `92b80ac` resolves to `saklawchamber`. These records do
not establish the cause of every historical CLI failure.

If this error recurs, check `git log -1 --format=fuller`, verify that the author
email belongs to the intended GitHub account, and check that account's Vercel
Git connection and team access. On Hobby, private-repository deployment author
access is restricted to the team owner. Follow
[Vercel's collaboration troubleshooting](https://vercel.com/docs/deployments/troubleshoot-project-collaboration).
Signing into the CLI alone does not repair Git author attribution. Do not
rewrite commit authors or borrow another person's email to bypass this check.

## Railway

Use the existing `sak_os` service in project `saklawchamber`. The Railway environment is named `production`; this does not mean the application's fictional pilot has been accepted for production business use.

`railway.toml` selects `apps/api/Dockerfile`. The image installs pinned `requirements.txt`, copies only backend code and fictional fixtures, then runs Uvicorn on Railway’s assigned `PORT`. `/health` is the deployment health check and verifies a database query; a failed database connection returns 503 without exposing credentials.

Required variables:

| Name | Purpose |
| --- | --- |
| `DATABASE_URL` | Supabase session-pooler PostgreSQL URI, with port 5432 |
| `SECRET_KEY` | Generated application secret; keep private |
| `MCP_AUTH_TOKEN` | Generated gateway bearer token; enter it through each AI client’s secure authentication settings |
| `ENVIRONMENT` | `staging` for the fictional pilot; `production` only after production access controls and release acceptance |
| `SEED_FIXTURES` | `false` on hosted services; avoids silently inserting demonstration data |
| `DATABASE_SSL_ROOT_CERT` | Optional path to the project’s trusted database root certificate, when required by its certificate chain |

Do not put values in Git, chat, logs, CLI arguments or container build arguments. CLI variable changes can use stdin, with deploys deferred until related settings are complete. Preserve existing bindings and inspect names/presence before generating new values.

Use Supabase’s **Connect → Session pooler** connection string. Copy the exact host and username from the project, rather than deriving a host from its region. `postgres://`, `postgresql://` and `postgresql+asyncpg://` URLs are normalized to asyncpg. The backend uses a small application pool with connection health checks. Transaction-pooler port 6543 is rejected because SQLAlchemy’s asyncpg prepared statements need session mode.

All remote connections verify TLS certificates and hostnames, even if the URL specifies `sslmode=require`. Supabase hostnames additionally trust the bundled public Supabase database CA in `apps/api/certs/`, downloaded from the official dashboard endpoint. Its provenance is recorded beside the certificate. For another provider or a future root rotation, supply the trusted root through `DATABASE_SSL_ROOT_CERT`; never disable verification. Local test PostgreSQL may use unencrypted loopback connections.

## Supabase migrations and access

The repository migrations establish the nine CRM tables and indexes, then revoke direct browser-role access to those tables and public access to the administrative `rls_auto_enable` event-trigger function. Migration timestamps match the hosted history.

Apply new migrations through the authenticated Supabase CLI or project-scoped MCP `apply_migration`. Review migration SQL before execution. The baseline uses `CREATE TABLE IF NOT EXISTS` and preserves existing data; it does not upgrade arbitrary incompatible schemas. Inspect existing columns before using it on a different project.

RLS remains enabled. There are intentionally no `anon` or `authenticated` allow-all policies: access goes through the backend's database login and business services. The Supabase advisor therefore reports informational “RLS enabled, no policy” findings. Those are expected for this backend-only access model. Do not grant direct browser access merely to clear the informational notices. The security warning for the public administrative function was fixed by revoking `EXECUTE` while retaining the automatic RLS event trigger.

Verify migrations, foreign keys, indexes, RLS and table grants, and compare record counts before and after. Current hosted data is fictional. Migrations do not seed or modify client records. To intentionally populate a clean pilot database, run `init_db(seed=True)` against its verified staging connection; do not run fixture seeding on production business data.

## Smoke checks after deployment

1. Railway `/health` returns HTTP 200, `status=healthy`, `database.engine=postgresql` and `database.status=connected`.
2. Vercel `/health` returns the same backend response through its proxy.
3. Vercel `/api/me`, `/api/enquiries` and `/api/contacts` return the expected fictional pilot context and records.
4. The browser loads Newsreader and Inter, renders the plum/ivory workspace, and correctly identifies unavailable service states.
5. An authenticated MCP `tools/list` returns the supported tools. A request without a bearer token returns 401. Keep real-client read/write acceptance separate from these protocol checks.

Local browser tests cover intake, next-action updates, activity history, restricted pilot accounts, error/empty states, keyboard navigation, WCAG checks and list/detail/form screenshots at 1440, 1280, 1024, 768 and 390px. Manual design and business acceptance stays with Mahad.

## Recovery and limitations

Roll back application deployments through Vercel/Railway if a release fails. Database migrations are additive and privilege-hardening changes; do not reset the Supabase database to roll back an interface change. Restore privileges only after reviewing the intended access model. Never delete hosted records as a setup shortcut.

The pilot API still uses fixture user IDs and a shared MCP token. It is not production staff authentication or tenant isolation. Completing this deployment does not mark P01’s real Claude/ChatGPT or manual acceptance gates passed.

The repository previously contained a Supabase MCP credential header. It has been removed from tracked configuration, with the current local binding retained in ignored `.agents/mcp_config.local.json`. Because an older commit contained it, rotate that provider credential in the account's secure settings; removing the latest copy does not erase Git history.
