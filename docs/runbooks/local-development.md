# Local development and tools

## Development

Use Node.js 22+ and Python 3.12 (the CI version). `.nvmrc` and
`.python-version` record these defaults. On Windows, install Python 3.12 with
`py install 3.12` if it is not already available. Open a new terminal after
installing system tools so it picks up PATH changes.

From this checkout, the repeatable setup command is:

```sh
npm run setup
npm run dev:all
```

Setup installs the locked Node packages, creates `.venv`, installs the Python
requirements, checks their compatibility, downloads Playwright Chromium, and
creates an ignored `.env` with distinct random local secrets. It preserves an
existing `.env` and database. No virtual environment activation is needed for
the npm commands. On Windows PowerShell, `npm.cmd` and `npx.cmd` also work if
execution policy prevents the `.ps1` wrappers from running.

Open **http://localhost:3000** for the workspace and
**http://127.0.0.1:8000/docs** for the API explorer. `npm run dev:all` runs both
servers on loopback; Ctrl+C stops both. For separate terminals, use
`npm run dev:api` and `npm run dev`.

The local database uses fictional fixtures and SQLite. Docker, a hosted database,
and external provider credentials are not needed for this development mode.
Local Supabase OAuth is intentionally unconfigured. New local `.env` files enable
the isolated fictional sign-in button on `/sign-in`; existing local setups may
add `ALLOW_TEST_AUTH=true` to `.env` and restart the API. This works only with
`ENVIRONMENT=test`. Hosted staff use Supabase sign-in and management-controlled
onboarding as described in the runbook below.

For a manual installation instead:

```sh
npm ci
python -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements-dev.txt
```

On Windows, create the environment with `py -3.12 -m venv .venv` and run
`.venv\Scripts\python.exe -m pip install -r requirements-dev.txt`.

Create an ignored `.env` with `ENVIRONMENT=test`, `DATABASE_URL=sqlite+aiosqlite:///./sak_os.db`, and distinct generated values for `SECRET_KEY` and `MCP_AUTH_TOKEN`. Do not reuse local credentials in a hosted deployment. Existing `.env` files must be preserved. The backend loads this file automatically.

Run in separate terminals:

```sh
python -m uvicorn apps.api.main:app --host 127.0.0.1 --port 8000 --reload
npm run dev
```

SQLite schema and fictional fixtures initialize automatically in test mode. PostgreSQL schema changes use the versioned files in `supabase/migrations/`; the hosted application does not create tables on startup. `SEED_FIXTURES=false` prevents automatic fixture seeding in hosted environments.

## Validation

```sh
npm run test:api
npm run lint
npm run typecheck
npm run build
npm run test:ui
```

`test:api` and browser tests select `.venv` automatically when present and use
the active Python otherwise, including in CI. `typecheck` generates Next.js
route types before checking TypeScript, so it also works on a fresh checkout.

Browser tests start their own backend and frontend, using a separate SQLite database and `.next-ui-test` build directory. If using an installed Chromium, set `PLAYWRIGHT_CHROMIUM_EXECUTABLE` to its executable path. Screenshots and failure traces are written to ignored `test-results/`.

The dashboard uses the plum/ivory tokens in `brand/`, with self-hosted Newsreader/Inter through `next/font`. `/design-system` is a component reference. It does not operate on CRM records.

## Development tools and MCP

The project pins Supabase CLI, Next.js DevTools MCP and Playwright MCP as dev
dependencies. `npm ci` installs their exact lockfile versions. The Next.js
DevTools dependency uses an MCP SDK override to 1.32.1 to avoid advisories in
its bundled 1.25.2 SDK; keep the MCP initialization check when updating it.

| Tool | Command or configuration | Purpose |
| --- | --- | --- |
| GitHub CLI | `gh auth status`, `gh run list` | Repository and CI work |
| Supabase CLI | `npx supabase --help` | Database/migration tooling |
| Vercel CLI | `vercel --version`, `vercel login` | Frontend hosting |
| Railway CLI | `railway --version`, `railway login` | Backend hosting |
| Next.js DevTools MCP | `.codex/config.toml`, `.mcp.json` | Live Next.js diagnostics |
| Playwright MCP | Same configuration files | Isolated headless Chrome browsing |
| Supabase MCP | Same configuration files | Read-only inspection scoped to the existing project |

GitHub, Vercel and Railway CLIs are machine tools. On a new Windows machine:

```powershell
winget install --id GitHub.cli --exact --scope user --source winget
npm.cmd install --global vercel@64.0.2 @railway/cli@5.68.0
gh auth login
```

Codex reads project MCP configuration in a trusted checkout. Restart/reload
Codex after changing it, then inspect `codex mcp list`. For Supabase OAuth use
`codex mcp login supabase`; each developer signs in with their own account.
The `.mcp.json` provides equivalent settings for compatible clients. Playwright
MCP uses installed Google Chrome with an isolated profile; the test suite uses
the Chromium downloaded by setup.

Supabase MCP OAuth and Supabase CLI login are separate. For unattended CLI use,
supply a project-appropriate scoped `SUPABASE_ACCESS_TOKEN` through your secure
environment. `npx supabase login` offers an interactive login when needed.
Vercel and Railway also require their own sign-ins before hosted operations.
Installing these tools does not deploy code or apply hosted migrations.

Configuration follows [Codex MCP documentation](https://developers.openai.com/codex/mcp),
the installed Next.js guide at `node_modules/next/dist/docs/01-app/02-guides/mcp.md`,
and [Supabase MCP documentation](https://supabase.com/docs/guides/ai-tools/mcp).
