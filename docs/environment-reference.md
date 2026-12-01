# Counsel Standard — Environment Reference

This document maps every environment variable read by Next.js (`app/`, `next.config.ts`) and FastAPI (`apps/api/core/config.py`, `apps/api/`), its owning runtime, source, and required environments.

> **Security rule:** Never commit `.env` or `.env.local`, and never print secret values in logs, chat, screenshots, or client bundles. Only `NEXT_PUBLIC_*` variables are exposed to browser code.

## 1. Runtime Ownership Summary

- **Vercel (Next.js frontend):** Holds `FIRM_WORKSPACES_ENABLED`, `NEON_AUTH_BASE_URL`, `NEON_AUTH_COOKIE_SECRET`, `API_BASE_URL`, and `NEXT_PUBLIC_LEGACY_PILOT_ENABLED`.
- **Render (FastAPI backend & worker):** Holds `ENVIRONMENT`, `DATABASE_URL`, `SECRET_KEY`, `PROVIDER_ENCRYPTION_KEY`, `NEON_WORKSPACE_AUTH_URL`, `WORKSPACE_WORKER_ENABLED`, `OPERATOR_API_TOKEN`, Meta, Composio, AI, Scanner, and Email secrets.
- **Per-firm Tenant Store (`workspace_provider_connections`, `workspace_resource_grants`):** Stores individual firm OAuth tokens, Meta `phone_number_id` / WABA tokens, and Asana/SharePoint selections encrypted with `PROVIDER_ENCRYPTION_KEY`. Never store per-firm customer tokens in `.env`.

## 2. Variable Reference

### Core & Feature Flags

| Variable | Runtime | Purpose | Source | Required In |
| --- | --- | --- | --- | --- |
| `ENVIRONMENT` | FastAPI | `test`, `staging`, or `production` | Deployment config | All |
| `HOST` / `PORT` / `LOG_LEVEL` | FastAPI | Uvicorn bind & logging level | Deployment config | All |
| `APP_PUBLIC_URL` | FastAPI | Public frontend origin for callbacks | Vercel domain | Staging, Prod |
| `MCP_PUBLIC_URL` | FastAPI | Public MCP endpoint URL (if enabled) | Render URL | Optional |
| `FIRM_WORKSPACES_ENABLED` | Both | Enables multi-tenant `/workspaces` routes | Config | All |
| `WORKSPACE_WORKER_ENABLED` | FastAPI | Runs background job worker loop | Config | Staging, Prod |
| `LEGACY_PILOT_ENABLED` | FastAPI | Enables legacy single-firm pilot routes (`false` in prod) | Config | Optional (`false`) |
| `NEXT_PUBLIC_LEGACY_PILOT_ENABLED` | Browser/Next | Allows legacy `(workspace)` UI routes (`false` in prod) | Config | Optional (`false`) |
| `SEED_FIXTURES` | FastAPI | Seeds local fictional fixtures (`false` in staging/prod) | Config | All |

### Frontend Proxy & Build (Next.js / Vercel)

| Variable | Runtime | Purpose | Source | Required In |
| --- | --- | --- | --- | --- |
| `API_BASE_URL` | Next.js Server | Server-side proxy target for `/api/firm-workspaces/*` | Render URL | Staging, Prod |
| `NEXT_DIST_DIR` | Next.js Build | Custom `.next` dir for isolated UI test runs | Playwright | Local UI tests |

### Database & Migrations (Neon PostgreSQL)

| Variable | Runtime | Purpose | Source | Required In |
| --- | --- | --- | --- | --- |
| `DATABASE_URL` | FastAPI / Migrator | Async SQLAlchemy URL (`postgresql+asyncpg://...` or `sqlite+aiosqlite://...`) | Neon Console | All |
| `DATABASE_SSL_ROOT_CERT` | FastAPI | Optional CA bundle path for verified Postgres TLS | Host secret | Optional |
| `APPLY_NEON_MIGRATIONS` | Render Start | Runs `apps.api.db.migrate_neon` on boot | `render.yaml` | Staging, Prod |

> **Migration vs Runtime Credentials:** If production uses a least-privilege runtime database role (without `ALTER TABLE` / DDL rights), supply the owner/migrator `DATABASE_URL` only to the migration step (`python -m apps.api.db.migrate_neon`) and use the restricted application role for the Render web service runtime.

### Neon Authentication

| Variable | Runtime | Purpose | Source | Required In |
| --- | --- | --- | --- | --- |
| `NEON_AUTH_BASE_URL` | Next.js Server | Neon Auth BetterAuth base URL | Neon Console | Staging, Prod |
| `NEON_AUTH_COOKIE_SECRET` | Next.js Server | 32+ char cookie signing secret | Generated | Staging, Prod |
| `NEON_WORKSPACE_AUTH_URL` | FastAPI | Neon Auth base URL for server-side session verification | Neon Console | Staging, Prod |
| `NEON_DEMO_AUTH_URL` | FastAPI | Optional legacy demo auth URL | Neon Console | Optional |

### Provider Security & Encryption

| Variable | Runtime | Purpose | Source | Required In |
| --- | --- | --- | --- | --- |
| `SECRET_KEY` | FastAPI | Session/HMAC state signing key (min 32 chars in prod) | Generated | All |
| `PROVIDER_ENCRYPTION_KEY` | FastAPI | Fernet key (32 url-safe base64 bytes) for tenant tokens | Generated | Staging, Prod |
| `MCP_AUTH_TOKEN` | FastAPI | Legacy MCP token (required by `Settings` loader) | Generated | All |

### Meta WhatsApp Business

| Variable | Runtime | Purpose | Source | Required In |
| --- | --- | --- | --- | --- |
| `META_APP_ID` | FastAPI | Meta App ID for Embedded Signup | Meta Developers | Live WhatsApp |
| `META_APP_SECRET` | FastAPI | App secret for `X-Hub-Signature-256` & OAuth exchange | Meta Developers | Live WhatsApp |
| `META_WEBHOOK_VERIFY_TOKEN` | FastAPI | Webhook hub challenge verification token | Generated | Live WhatsApp |
| `META_GRAPH_VERSION` | FastAPI | Graph API version (default `v23.0`) | Meta Docs | Live WhatsApp |
| `META_OUTBOUND_ENABLED` | FastAPI | Enables live Meta outbound sends (`false` = dry-run/blocked) | Config | Live WhatsApp |
| `META_MEDIA_HOST_SUFFIXES` | FastAPI | Allowed Meta media CDN host suffixes | Config | Live WhatsApp |

### Composio (Asana & SharePoint)

| Variable | Runtime | Purpose | Source | Required In |
| --- | --- | --- | --- | --- |
| `COMPOSIO_API_KEY` | FastAPI | Platform Composio API key | Composio Dashboard | Live Integrations |
| `COMPOSIO_ASANA_AUTH_CONFIG_ID` | FastAPI | Platform Asana OAuth auth config ID | Composio Dashboard | Live Asana |
| `COMPOSIO_SHAREPOINT_AUTH_CONFIG_ID` | FastAPI | Platform SharePoint OAuth auth config ID | Composio Dashboard | Live SharePoint |
| `COMPOSIO_WEBHOOK_SECRET` | FastAPI | Webhook HMAC verification secret | Composio Dashboard | Optional |

### AI & Retrieval

| Variable | Runtime | Purpose | Source | Required In |
| --- | --- | --- | --- | --- |
| `AI_MODEL_API_URL` | FastAPI | OpenAI-compatible chat completions endpoint | Model Provider | Live AI |
| `AI_MODEL_API_KEY` | FastAPI | Model provider API key | Model Provider | Live AI |
| `AI_MODEL_NAME` | FastAPI | Model identifier | Model Provider | Live AI |
| `AI_MODEL_REASONING_EFFORT` | FastAPI | `low` / `medium` / `high` | Config | Optional |
| `AI_MODEL_COMPLETION_TOKENS` | FastAPI | Max completion tokens (default `4096`) | Config | Optional |
| `EMBEDDING_API_URL` / `EMBEDDING_API_KEY` / `EMBEDDING_MODEL` | FastAPI | Vector embedding endpoint & model | Model Provider | Optional |

### Documents, Scanner, OCR & Email

| Variable | Runtime | Purpose | Source | Required In |
| --- | --- | --- | --- | --- |
| `SCANNER_URL` | FastAPI | Malware scan webhook/service for non-txt uploads | Security Scanner | Prod Documents |
| `CPU_OCR_ENABLED` / `CPU_OCR_LANGUAGES` / `OMP_THREAD_LIMIT` | FastAPI | Local Tesseract OCR fallback settings | Config | Optional |
| `BAIDU_OCR_ENABLED` / `BAIDU_OCR_WORKER_URL` / `BAIDU_OCR_WORKER_TOKEN` | FastAPI | Remote OCR worker settings | OCR Worker | Optional |
| `EMAIL_API_URL` / `EMAIL_API_KEY` / `EMAIL_FROM` | FastAPI | Resend-compatible email delivery for staff alerts | Email Provider | Optional Email |
| `SUPPORT_EMAIL` | FastAPI | Firm support contact displayed in UI & billing | Operations | Staging, Prod |

### Operator & Commercial

| Variable | Runtime | Purpose | Source | Required In |
| --- | --- | --- | --- | --- |
| `OPERATOR_API_TOKEN` | FastAPI | Bearer token for `/api/operator/workspaces/*` | Generated | Staging, Prod |
| `PUSH_ENABLED` / `PUSH_VAPID_*` | FastAPI | Web push VAPID credentials | Generated | Optional |

## 3. Manual Configuration Checklist (For Missing Hosted Values)

- **Local Development:** Local tests and UI mocks run without Meta, Composio, AI, Scanner, or Email keys. Missing keys block only live external calls to those respective providers (AI returns `503` cleanly; non-txt malware scanning stays `pending` without `SCANNER_URL`).
- **Production / Staging:** Provision Meta (`META_APP_ID`, `META_APP_SECRET`, `META_WEBHOOK_VERIFY_TOKEN`), Composio (`COMPOSIO_API_KEY`, `COMPOSIO_ASANA_AUTH_CONFIG_ID`, `COMPOSIO_SHAREPOINT_AUTH_CONFIG_ID`), AI (`AI_MODEL_API_URL`, `AI_MODEL_API_KEY`, `AI_MODEL_NAME`), `SCANNER_URL`, and Email (`EMAIL_API_URL`, `EMAIL_API_KEY`, `EMAIL_FROM`) in Render before enabling live firm pilots.
