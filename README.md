# Counsel Standard

Counsel Standard is a legal CRM SaaS under development. The goal is a firm-owned workspace for enquiries, conversations, follow-ups, documents, connected work and reviewed AI assistance. Read the [PRD](PRD.md) for the full product, [build tasks](TASKS.md) for release gates, and [current authorization status](docs/product/firm-authorization.md) before treating any feature as customer-ready.

## Current state

This repository contains a Next.js 16 interface, FastAPI backend, and the firm-scoped workspace stack (`app/workspaces/` and `apps/api/routers/workspace*.py`) backed by Neon PostgreSQL with RLS policies and per-firm encrypted provider credentials. The legacy fictional single-firm pilot routes are contained behind `LEGACY_PILOT_ENABLED=false` (and `NEXT_PUBLIC_LEGACY_PILOT_ENABLED` defaulting to disabled), redirecting to `/workspaces` on the frontend and returning HTTP `404` on the backend when disabled. The repository does not prove that live Meta business verification/pilot numbers, Composio auth configs, live malware scanning, live email delivery, billing credentials, or production two-firm acceptance have been completed; see [release evidence](docs/release-evidence.md) for verified vs. pending external items.

The first release requires firm-scoped records and permissions, onboarding, CRM, a real WhatsApp shared inbox, website intake, per-firm Asana and SharePoint connections, reviewed AI assistance, audit, support and commercial operations. Email and remote MCP connections have separate acceptance gates. See the PRD for exact scope.

## Local development

Requirements: Node.js 22+ and Python 3.12.

```sh
npm run setup
npm run dev:all
```

Open http://localhost:3000 and http://127.0.0.1:8000/docs. Local test mode uses fictional records and SQLite. Keep secrets in the ignored `.env`; copy only placeholders from [environment example](.env.example). Never use local fixture identities or API tokens as customer credentials. [Local guide](docs/runbooks/local-development.md) describes verification commands.

## Repository map

| Path | Purpose |
| --- | --- |
| `app/` | Next.js interface and frontend proxy routes |
| `apps/api/` | FastAPI, CRM, agents, provider adapters, workers and database models |
| `apps/mcp/` | Existing assistant gateway; commercial firm scoping remains open |
| `fixtures/` | Fictional demo/test records |
| `supabase/migrations/` | Existing versioned SQL, currently applied by the Neon migration runner; provider-specific paths need consolidation |
| `tests/` | API and browser checks |
| `docs/` | Current product, integration, setup and operations guidance |

The [staging guide](docs/runbooks/counsel-standard-configuration.md) describes a proposed Neon/Render/Vercel path. Configure and verify a dedicated environment before external access. No provider integration should be turned on simply because it has a UI card or an environment variable.

## Development workflow

Use [TASKS.md](TASKS.md) in sequence. Keep changes small, run relevant checks, record what was actually verified, and push coherent increments. Do not label an integration connected until real authorization and a test operation succeed. Do not put real firm data, credentials, messages or documents in this repository.
