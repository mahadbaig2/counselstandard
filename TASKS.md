# Counsel Standard build tasks and release gates

This checklist implements [PRD.md](PRD.md). Status means verified behavior, not the existence of a screen or mock. Record commit, environment, command output, customer acceptance and remaining limits in the relevant PR. Push coherent increments while working. Every release must preserve firm access controls, audit, retry behavior and accessible failure states. See [release-evidence.md](docs/release-evidence.md) for the full requirement evidence matrix.

## Current baseline

- [x] Repository copied with reusable Next.js/FastAPI CRM code and fictional fixtures.
- [x] Initial firm membership lookup and revocation check for a selected firm context.
- [x] Neon Auth path and disposable fictional per-account demo workspace.
- [x] CRM contacts, enquiries, conversations, documents, vectors and jobs scoped to firm (`app/workspaces/` and `apps/api/routers/workspace*.py`).
- [x] Real firm onboarding and provider authorization code paths implemented (Meta & Composio adapters; live provider verification pending).
- [x] Production auth, invoiced pilot billing, operations and support code paths implemented (live staging/pilot sign-off pending).

These checked items describe code paths and mocked automated tests; no external service is considered live by this checklist.

## 0. Inventory and clean foundation

- [x] Inventory routes, models, worker jobs, prompts, vectors, credentials, test data and deployed settings. Keep a threat model (`docs/threat-model.md`) and record decisions.
- [x] Remove provider-specific demo destinations, stale URLs and client branding from active paths; static check enforces zero global pilot IDs; legacy pilot stack contained behind `LEGACY_PILOT_ENABLED=false`.
- [x] Confirm local boot, lint, typecheck, API tests and build (`npm.cmd run test:api`, `lint`, `typecheck`, `build`). UI Playwright/a11y specs written (`tests/ui/workspaces-a11y.spec.ts`); execution requires `npx playwright install`.
- [ ] Select initial market, data region, plan/limits, support contact and two design partner workflows (requires business owner decision).
- **Gate:** repeatable clean setup with no outbound actions enabled and no customer data in the repo.

## 1. Tenant foundation

- [x] Establish separate dev/staging/production configuration templates (`.env.example`, `render.yaml`) and standardize on Neon Auth + PostgreSQL for firm workspaces.
- [x] Extend organization ownership to every relevant row, uniqueness constraint, vector chunk, file, job, webhook, provider grant and audit event (`supabase/migrations/20261201090000`–`20261201160000`).
- [x] Enforce firm membership, role permissions and suspended-firm read-only guards in API/worker (`scope(..., write=True)`) and PostgreSQL RLS migrations; explicit firm selection in `/workspaces`.
- [x] Automated cross-tenant, revoked-member, and suspended-firm isolation matrix (`tests/test_workspace_isolation_matrix.py`). Live Postgres RLS rehearsal and two-firm staging run pending `psql`/staging DB.
- **Gate:** zero cross-firm access in adversarial and normal journeys, with migration and restore rehearsals (`docs/runbooks/backup-restore.md`).

## 2. Core CRM and onboarding

- [x] Owner signup, firm settings, invitations, roles (`owner`, `admin`, `lawyer`, `reviewer`, `staff`, `viewer`), service catalogue, ownership/routing and business hours.
- [x] Contacts, organisations, normalization, consent/opt-out, duplicate/merge review, enquiries, stage transitions, timeline, matter handoffs/evidence, search and firm-scoped overview.
- [x] Scoped website intake API with consent, deduplication, daily cap, and `intake_failed` alert visibility.
- [x] Fictional demo isolation (`LEGACY_PILOT_ENABLED=false`), loading/empty/failure states, JSON export, supervised CSV dry-run/commit import and closure requests.
- **Gate:** a new firm and invited staff complete a website-enquiry-to-matter journey without developer changes (live staging acceptance pending).

## 3. Real channel and application connections

- [ ] Create Counsel Standard Meta app and confirm review/business requirements; verify two live pilot numbers (manual Meta setup required).
- [x] Meta webhook signature verification (`X-Hub-Signature-256`), per-firm `phone_number_id` routing, shared inbox, takeover, 24h/template send policy and timeout reconciliation (`tests/test_workspace_whatsapp.py`, mocked Meta Graph API).
- [ ] Create Counsel Standard Composio setup with live auth configs and pilot firm accounts (manual Composio setup required).
- [x] Per-firm Composio Asana/SharePoint OAuth, verified resource grants, task/document linking, health/reconnect/disconnect and job revocation blocking (`tests/test_workspace_integrations.py`, mocked Composio API).
- **Gate:** two eligible firms independently connect and complete real bounded journeys without cross-routing (pending live Meta & Composio verification).

## 4. Knowledge and controlled AI

- [x] Firm-scoped approved sources, multi-format documents (10 MiB, magic-byte check, quarantine scan hook, versioning, text extraction) and chunk retrieval (`tests/test_workspace_documents_ai.py`).
- [x] Summaries, Q&A citations, follow-up drafts, exact-version approval, `<untrusted_content>` prompt-injection delimiters and human takeover.
- [x] Monthly AI budget limits, 503 outage fallback, and `WorkspaceAgentRun` audit of tool intent and outcome.
- **Gate:** unauthorized or stale instructions cannot read another firm's data or send externally; staff can complete the core flow without AI.

## 5. Commercial and production readiness

- [x] Invoiced pilot subscriptions, seat/WhatsApp/AI entitlement enforcement, and operator subscription management (`tests/test_workspace_ops_billing.py`); automated payment gateway deferred or invoiced pilot documented.
- [ ] Accurate marketing and help pages, product terms/privacy after legal review, onboarding/support ownership and live incident process (manual legal/business sign-off required).
- [x] Monitoring, durable queue replay, backup/restore, incident runbooks (`docs/runbooks/`) and accessibility spec (`tests/ui/workspaces-a11y.spec.ts`); Playwright browser install (`npx playwright install`) and load exercises pending.
- [ ] Two real firms complete supported onboarding and a sustained workflow; resolve critical findings.
- **Gate:** all P0 requirements have evidence and an operational owner before public sale.

## 6. After launch

- [ ] Gmail/Outlook mailbox scope, consent, indexing, drafts and separate send authorization.
- [ ] Remote MCP with client-by-client installation, auth, tenant and revocation tests.
- [ ] Richer matter work, imports, reports and additional integrations guided by real customer usage.
- **Gate:** each new capability has its own real provider/customer acceptance record and accurate public claim.
