# Counsel Standard build tasks and release gates

This checklist implements [PRD.md](PRD.md). Status means verified behavior, not the existence of a screen or mock. Record commit, environment, command output, customer acceptance and remaining limits in the relevant PR. Push coherent increments while working. Every release must preserve firm access controls, audit, retry behavior and accessible failure states.

## Current baseline

- [x] Repository copied with reusable Next.js/FastAPI CRM code and fictional fixtures.
- [x] Initial firm membership lookup and revocation check for a selected firm context.
- [x] Neon Auth path and disposable fictional per-account demo workspace.
- [ ] CRM contacts, enquiries, conversations, documents, vectors and jobs scoped to firm.
- [ ] Real firm onboarding and provider authorization.
- [ ] Production auth, billing, operations and support accepted.

These checked items describe code paths only; no external service is considered live by this checklist.

## 0. Inventory and clean foundation

- [ ] Inventory routes, models, worker jobs, prompts, vectors, credentials, test data and deployed settings. Keep a threat model and record decisions.
- [ ] Remove provider-specific demo destinations, stale URLs and client branding from active paths; scan tracked files and Git history for secrets and rotate any confirmed exposed credential.
- [ ] Confirm local boot, lint, typecheck, API tests, build and representative UI tests; list baseline failures separately.
- [ ] Select initial market, data region, plan/limits, support contact and two design partner workflows.
- **Gate:** repeatable clean setup with no outbound actions enabled and no customer data in the repo.

## 1. Tenant foundation

- [ ] Establish separate dev/staging/production resources and choose one supported auth/database path from the existing Neon and inherited Supabase code.
- [ ] Extend organization ownership to every relevant row, uniqueness constraint, vector chunk, file, job, webhook, provider grant and audit event; backfill and migrate safely.
- [ ] Enforce firm membership and role permissions for UI/API/worker/MCP, server-side and in database policy; explicit firm selection for multi-firm users.
- [ ] Test two firms with overlapping names, phones and emails; test revocation, exports, search, retries, media and assistant retrieval.
- **Gate:** zero cross-firm access in adversarial and normal journeys, with migration and restore rehearsals.

## 2. Core CRM and onboarding

- [ ] Owner signup, firm settings, invitations, roles, service catalogue, ownership/routing and business hours.
- [ ] Contacts, enquiries, next actions, minimal matters, audit timeline, search and true firm-scoped dashboard.
- [ ] Hosted or scoped website form with consent, deduplication and test submission.
- [ ] Fictional demo isolation, loading/empty/failure states and export workflow.
- **Gate:** a new firm and invited staff complete a website-enquiry-to-matter journey without developer changes.

## 3. Real channel and application connections

- [ ] Create Counsel Standard Meta app and confirm review/business requirements; implement embedded signup and per-firm WABA/phone/token lifecycle.
- [ ] Verify Meta callbacks; persist and route inbound events by firm; implement shared inbox, takeover, policy-safe outbound and delivery reconciliation.
- [ ] Create Counsel Standard Composio setup; per-firm Asana/SharePoint OAuth, resource selection, task/document linking and health/reconnect/disconnect.
- [ ] Test two firms in one deployment; spoof/replay, revoke, duplicate event, provider timeout and worker recovery cases.
- **Gate:** two eligible firms independently connect and complete real bounded journeys without cross-routing.

## 4. Knowledge and controlled AI

- [ ] Firm-scoped approved sources, document permissions and vector retrieval; replace firm-specific prompts.
- [ ] Summaries, citations, drafts, exact-version approval, prompt injection defense and human takeover.
- [ ] Cost/usage limits, outage fallback, audit of tool intent and provider outcome.
- **Gate:** unauthorized or stale instructions cannot read another firm's data or send externally; staff can complete the core flow without AI.

## 5. Commercial and production readiness

- [ ] Pricing/entitlements and either verified automated billing or a documented invoiced pilot with manual entitlement enforcement.
- [ ] Accurate marketing and help pages, product terms/privacy after legal review, onboarding/support and incident process.
- [ ] Monitoring, alert ownership, durable queue replay, backup/restore, rollback, accessibility and load exercises.
- [ ] Two real firms complete supported onboarding and a sustained workflow; resolve critical findings.
- **Gate:** all P0 requirements have evidence and an operational owner before public sale.

## 6. After launch

- [ ] Gmail/Outlook mailbox scope, consent, indexing, drafts and separate send authorization.
- [ ] Remote MCP with client-by-client installation, auth, tenant and revocation tests.
- [ ] Richer matter work, imports, reports and additional integrations guided by real customer usage.
- **Gate:** each new capability has its own real provider/customer acceptance record and accurate public claim.
