# Counsel Standard — Product Requirements Document

**Version:** 1.0 · **Date:** 29 November 2026 · **Owner:** Mahad Baig
**Status:** Target product specification; implementation and external services are not assumed complete.

## 1. Purpose and starting point

Counsel Standard is a subscription software product for law firms to manage enquiries, client communications, follow-ups, documents and early matter work in one accountable workspace. It should make a firm feel in control of its client relationships without requiring staff to learn a collection of disconnected tools. Its AI assistant helps staff find context, prepare work and execute permitted actions with human oversight.

The starting point is the code in this repository, copied from the single-organisation SAK OS / Alder Legal pilot. The user has supplied code, not verified Counsel Standard service configuration. The repository now includes an initial firm-membership boundary, a Neon Auth signup path, fictional per-account demo workspaces and a Neon/Render/Vercel staging configuration guide. These increments do not establish tenant-safe CRM records or a working commercial service. Meta, WhatsApp, Composio, customer provider connections and production deployment require separate configuration and live verification. UI screens, seed data, tests and local mock flows are not evidence of connected services.

This PRD is the source of product scope and acceptance criteria. The existing README.md, TASKS.md, fixtures and old environment examples describe the earlier pilot and must be brought into line with this PRD during implementation. A proposed feature is not complete simply because a similar pilot path exists.

### Code baseline to reuse and verify

| Area in repository | Existing starting point | Commercial gap |
| --- | --- | --- |
| Next.js workspace and FastAPI API | Enquiry, inbox, settings, automation and assistant UI; CRM routes and business logic | Replace SAK-specific copy, static metrics and single-firm assumptions; verify every real journey |
| Postgres models and auth | Organisation/staff models and initial firm-membership migration; inherited Supabase OAuth plus newer Neon Auth demo path | Tenant-scoped CRM tables/constraints, RLS, selected workspace, reconciled identity model and verified production auth |
| Meta WhatsApp adapter and webhook | Single configured phone/token, webhook forwarding, messages and pilot controls | Counsel Standard Meta setup, embedded signup, firm-number routing, secure token lifecycle and two-firm tests |
| Composio provider clients | Pilot Asana/SharePoint allowlist and fixed connected account/resource configuration | Per-firm OAuth, resource grants, status, revocation, reconciliation and verified provider operations |
| AI graph, knowledge and MCP | Pilot prompts, knowledge retrieval, approvals and custom assistant integrations | Firm-scoped prompts/vectors/tools, independent consent, security review and actual client compatibility |
| CI and tests | API tests, UI tests, lint/typecheck/build commands; initial membership tests | Isolation across all record paths, connector onboarding, failure recovery, billing and real-firm acceptance evidence |

This is an inventory of code paths, not a claim that any service is configured or fit for use by multiple firms.

## 2. Product promise, audience and outcomes

**Primary buyer:** owner, managing partner or operations lead at a small or midsize law firm.

**Primary users:** intake staff, lawyers, matter owners and firm administrators.

**Initial sales motion:** founder-assisted setup for a small number of design partner firms, followed by repeatable self-service onboarding.
**Geography:** globally marketable, with actual country, Meta/WhatsApp, data location, provider and billing availability disclosed per market before accepting a customer.

### Jobs to be done

1. Capture a new enquiry from WhatsApp, a website form or staff entry; assign it and make the next action visible.
2. See the relationship between a person, their enquiries, messages, documents, tasks and matters without searching five systems.
3. Reply as a team, prevent simultaneous or unattended replies, and know what was sent and delivered.
4. Connect the firm's own WhatsApp business assets and approved applications without the vendor editing environment variables for each firm.
5. Let an assistant summarize, retrieve and draft with source context; require a person and appropriate authority for consequential actions.
6. Know when a provider connection or automation fails and recover work without duplicating messages or records.

### Success measures

| Measure | Definition | Initial acceptance target |
| --- | --- | --- |
| Enquiry ownership | Percentage of new enquiries with an assigned owner and next action | 95% within one working day during design partner pilots |
| Capture reliability | Successfully persisted valid inbound events / valid provider deliveries | 99.5% measured during pilot, with exceptions reviewed |
| Time to first meaningful response | Business hours from new inbound enquiry to staff or approved reply | Baseline first; set customer-specific target after measurement |
| Onboarding completion | Firms completing workspace, team and one verified inbound channel | Observe each step and reduce manual interventions |
| AI safety | Unauthorized or unapproved external actions in adversarial test suite | Zero |
| Isolation | Cross-firm reads or writes in automated and manual tests | Zero |
| Recovery | Failed inbound/outbound jobs with visible error, retry or resolution | 100% of detected failures visible to an operator |

Product analytics must avoid copying confidential message bodies, document contents or prompts into analytics providers.

## 3. Scope and release boundaries

| Release | Included | Explicit boundary |
| --- | --- | --- |
| First sellable release | Firm signup and assisted onboarding; multi-tenant CRM; roles; contacts, enquiries and next actions; WhatsApp shared inbox; website intake; Composio-based Asana and SharePoint connections; document references; audit and integration health; useful AI summaries/drafts with approvals; subscription and support operations | One firm can operate without using AI. Provider access and actual market eligibility must be verified. |
| Shortly after launch | Gmail and Outlook connection, email history and draft workflows; richer task and document synchronization; imports; standard reports; configurable templates; remote MCP for supported clients after security and compatibility checks | Do not advertise email or remote MCP as working before production verification. |
| Later | Deeper matter management, calendar, client portal, advanced billing, custom workflows, more connectors, multilingual AI, complex analytics, enterprise controls and region-specific hosting | Scope each against customer evidence and provider limits. |

First release is not a practice management system, accounting ledger, legal research authority, case filing service, autonomous lawyer or a replacement for the firm's existing document repository. Property operations, HR, payroll and other SAK-specific modules are excluded from the Counsel Standard launch.

## 4. Principles and product boundaries

- The firm owns its client records and connects its own eligible provider accounts; Counsel Standard operates the shared SaaS app and its integration infrastructure.
- Every data access is scoped to the selected firm. A person may belong to more than one firm, but must explicitly choose a workspace and can access only its permitted records.
- Human staff remain responsible for legal advice, conflict checks, client acceptance, engagement terms, fees, deadlines, filings and substantive communications.
- AI outputs distinguish original source facts, extracted suggestions and staff-confirmed facts. Messages, attachments and retrieved documents are untrusted input.
- A failed provider operation remains pending or failed; the UI never reports it as completed merely because a local request was accepted.
- Providers remain authoritative for their own delivery receipts and external artifacts; Counsel Standard owns its CRM records, links, workflow state and audit history.
- Each firm chooses its retention and access policies within available product controls; legal obligations and residency needs require customer review for the relevant jurisdiction.

## 5. Users, permissions and tenant model

| Role | Typical rights | Restrictions |
| --- | --- | --- |
| Firm owner | Billing, workspace settings, membership, integrations, full firm oversight | Cannot bypass immutable audit or provider rules |
| Firm administrator | Team, routing, connectors, templates and operational health | Billing rights separately granted |
| Intake staff | Assigned/shared intake, contacts, messages, follow-ups and drafts | No legal sign-off or unrestricted matter access |
| Lawyer / matter owner | Assigned enquiries and matters, evidence, approvals, correspondence | Sensitive data depends on assignment and firm policy |
| Reviewer | Approve defined outbound, AI or workflow proposals | Approval authority must be explicitly granted |
| Vendor support | Limited, time-bound access only upon firm authorization and audit | No standing access to firm content |

**TEN-01** Create a stable organisation record, memberships, role grants, optional matter assignments and active workspace selection. Handle invitation expiry, revocation, firm suspension and member removal.

**TEN-02** Every firm-owned row, object, vector chunk, audit event, job, webhook, provider link, conversation and file has an immutable organisation ID; enforce it server-side and at the database layer where supported. Do not rely on the browser-supplied organisation ID as authority.

**TEN-03** Scope all queries, uniqueness constraints, exports, search indexes, caching, realtime channels, file paths, message routing and external ID mappings to the firm. Define whether email, phone and provider IDs are globally unique or unique within a firm intentionally. A contact's phone may legitimately exist in multiple firms.

**TEN-04** Separate production, staging and development credentials and data. Firm-specific credentials are encrypted and revocable; secrets are never sent to the browser or logged.

**TEN-05** Apply authorization to the same business operations whether called by web UI, worker, webhook, API or MCP. Service-to-service calls still carry verified tenant context and limited capability.

**TEN-06** Audit actor, organisation, record, action, before/after where appropriate, request/correlation ID and outcome; restrict audit visibility and define retention. Support export and deletion workflows subject to retention holds.

**Acceptance:** Two firms may use the same contact email/number and the same service labels without leaking records. Cross-firm reads, writes, subscriptions, uploads, vector retrieval and queued jobs fail closed, including after a user changes workspace or loses membership.

## 6. End-to-end firm journey

1. Buyer creates an account, verifies email, accepts current terms and creates a firm workspace; or receives a controlled invitation for assisted setup.
2. Owner selects country, time zone, language, currency and business hours, then adds members and assigns roles.
3. Owner configures services, intake routing, stages, follow-up defaults and approved response templates. Show a sample workflow before enabling automations.
4. Owner connects WhatsApp through Meta's approved business onboarding flow and connects optional work tools through provider consent. Each connection undergoes verification.
5. Owner connects website intake through a scoped form token/API endpoint or hosted form. Send a test enquiry and show its destination.
6. Owner optionally imports contacts/enquiries from a reviewed CSV; dry run, deduplicate and preview conflicts before committing.
7. Staff receives a real enquiry, assigns it, replies or drafts with review, creates follow-up work and can trace the outcome.
8. Owner sees staff adoption, unanswered enquiries, provider health, usage and subscription state. The firm can export data and disconnect providers.

Show setup progress honestly: **not started → authorization pending → verifying → connected → degraded / disconnected**. Explain what each connection can read, write, import and send, and what historical data it cannot obtain.

## 7. Functional requirements

Priority labels: **P0** blocks first sellable release; **P1** is the next planned increment; **P2** is later. A P0 workflow must work with real services in staging and in a limited production pilot before public launch.

### 7.1 Workspace and administration

**ORG-01 [P0]** Owner can create/rename a firm, invite/revoke staff, assign roles, set locale/time zone/business hours and inspect the resulting permissions. Verify domain or firm identity only where the chosen provider/market requires it; never imply formal lawyer verification without a process.

**ORG-02 [P0]** Manage services, enquiry stages, ownership defaults, routing, notification preferences and templates per firm; version changes used by automation.

**ORG-03 [P0]** Replace SAK/Alder hard-coded names, mock connection badges, phone IDs, firm counts, URLs and environment-specific setup text with real firm state. Demo data is confined to a clearly identified demo workspace.

**ORG-04 [P1]** Add supervised import, export and workspace closure. Preview mappings and report failed rows. Export includes contacts, enquiries, messages and file references with access controls.

### 7.2 Contacts, enquiries and matters

**CRM-01 [P0]** Create/search/update people and organisations with names, normalized phones/emails, source and consent/preferences. Preserve original identifiers, handle shared numbers and surface duplicate candidates without blind merging.

**CRM-02 [P0]** Create enquiries from staff, website and connected WhatsApp; retain original submission, source, received time, channel and provenance. Contact matching is reviewable when ambiguous.

**CRM-03 [P0]** Track service, stage, priority, owner, next action, due time, blocker and activity timeline. Validate transitions and stale updates; show unattended, overdue and awaiting client work.

**CRM-04 [P0]** Support conversion of an enquiry into a minimal matter record with responsible lawyer, status, references and links to evidence. Require a human decision; do not claim conflict clearance or client instruction without explicit evidence.

**CRM-05 [P1]** Add configurable consultation, proposal and engagement states, matter checklists and richer handoffs after learning from pilot firms.

**Acceptance:** A duplicate website webhook or replayed message creates no duplicate enquiry; two staff editors see conflict resolution; a matter preserves its enquiry and conversation history.

### 7.3 WhatsApp connection and shared inbox

**WA-01 [P0]** Counsel Standard owns an approved Meta app and onboarding integration. An eligible firm owner uses Meta embedded signup/business authorization to select or create its business assets, grant required permissions and connect a WhatsApp Business Account and phone number. Eligibility, country coverage, verification, app review and business approval are explicit setup dependencies. Never embed a single firm's long-lived access token in shared code.

**WA-02 [P0]** Store tenant-scoped WABA, phone-number ID, token/authorization metadata, granted scopes, expiry/revocation and connection state securely. Map provider events to the correct firm using verified provider identifiers; reject unknown IDs and invalid webhook signatures. Support multiple firm numbers without cross-routing; define number ownership and reuse rules.

**WA-03 [P0]** Receive and persist valid inbound messages and supported attachments, deduplicate provider event IDs, correlate contacts/conversations and acknowledge promptly. Process asynchronously with durable retry, replay and dead-letter visibility. Verify media access and expiry behavior.

**WA-04 [P0]** Shared inbox shows assigned/unassigned conversations, unread state, staff ownership, internal notes, message direction, delivery state and human takeover. Avoid concurrent staff/agent sends; respect WhatsApp customer-service windows, approved templates, opt-out and other platform policies.

**WA-05 [P0]** Sending requires an authorized actor, correct firm/number, valid recipient and policy-compliant template/window. Persist the intended send before calling Meta, use idempotency/reconciliation for uncertain outcomes, and display queued/sent/delivered/failed/unknown accurately.

**WA-06 [P0]** Disconnect/reconnect and token expiry cause safe degradation with actionable setup guidance. Historical coverage is described honestly; connection is not assumed to import arbitrary old personal WhatsApp chats or groups.

**Acceptance:** Two firms with separate numbers can receive and send messages simultaneously; spoofed/replayed/unknown-number webhooks cannot create cross-firm data; a provider timeout does not cause two outbound replies.

### 7.4 Website intake and notifications

**WEB-01 [P0]** Offer a hosted intake form or a documented per-firm API/form token with spam controls, validation and configurable consent text. Secrets are scoped and rotatable. Preserve source URL and submission ID.

**WEB-02 [P0]** Route new enquiries and failures to the assigned staff queue; provide in-app alerts and optional email notification. Notification delivery never substitutes for the underlying saved record.

**WEB-03 [P1]** Embed/widget options, configurable fields and consent, webhook outbound subscriptions and stronger form analytics.

### 7.5 Composio and external applications

**INT-01 [P0]** Counsel Standard operates its own Composio developer setup. Firm owners connect Asana and SharePoint with a per-firm OAuth/account connection in Counsel Standard; grant only required scopes and explicitly select permitted Asana projects and SharePoint sites/folders. Verify each resource and permissions before activation.

**INT-02 [P0]** Persist firm-scoped connected account IDs, provider account, allowed resources, capability grants, connection status, last verification, expiry, webhook IDs and errors. No global fixed Asana project GID, connected account ID or SharePoint folder in runtime behavior.

**INT-03 [P0]** Create/link an Asana task for approved CRM work with actor, reference, owner mapping and external ID. Sync only explicitly owned fields, handle provider edits/conflicts and reconcile ambiguous timeouts before retrying writes.

**INT-04 [P0]** Link or upload approved documents to the firm's chosen SharePoint location; store source, file hash, permissions, external reference, version and filing state. Quarantine uncertain associations and scan/validate accepted file types.

**INT-05 [P0]** One integration health screen exposes authorization, selected resources, scopes, last sync, backlog, errors, retry, reconnect and disconnect. Revocation removes operational access; jobs cannot continue using revoked grants.

**INT-06 [P1]** Offer Gmail and Outlook OAuth connections for authorized mailboxes. Specify which mailboxes/folders are indexed, whose messages are visible, historic import range, draft vs send rights and provider limits. Begin with read and draft workflows; enable sending only after separate approval, permission and audit tests.

**INT-07 [P1]** Add additional Composio connectors only when a shared abstraction and per-provider verification cover permissions, webhook/reconciliation, rate limits and failure recovery. Composio simplifies OAuth and tool calls but does not replace firm authorization or Counsel Standard's tenant model.

**Acceptance:** Firm A's task/document operation cannot use Firm B's Composio account or selected resource. A disconnected grant blocks all subsequent queued writes and presents recovery guidance.

### 7.6 Documents and knowledge

**DOC-01 [P0]** Register documents against a firm, contact, enquiry or matter with uploader/source, access category, external reference, hash, status and version. Preserve original file separately from derived OCR, summary and embedding.

**DOC-02 [P0]** Enforce source permissions before fetch, preview, OCR or vector indexing. Firm-scoped document retrieval returns source citations and never includes another firm's chunks.

**DOC-03 [P0]** Provide firm-controlled approved knowledge for policies, service descriptions and response templates, with reviewer, source, version and effective date. Unsupported claims and stale material are labeled for staff review.

**DOC-04 [P1]** Required document checklists, version review, retention holds and migration utilities.

### 7.7 AI assistant, automation and MCP

**AI-01 [P0]** Assistant can answer questions about authorized firm records, summarize a captured conversation, suggest next actions, prepare a follow-up and draft replies with source references and uncertainty. It shows when data is missing or a connector is degraded. AI can be disabled per firm.

**AI-02 [P0]** Read operations inherit actor's membership and record permissions; tools use constrained business operations, never arbitrary SQL or direct provider credentials. Every retrieval filter includes organisation and any matter/document entitlement.

**AI-03 [P0]** Separate draft, approval and execution. Legal advice, engagement, external send, record merge and other consequential actions require the configured authorized person; approval binds an exact proposal and expires if underlying state changes.

**AI-04 [P0]** Defend against prompt injection in inbound messages, files and retrieved text; prohibit source content from granting authority or changing tool policy. Trace model/tool use, latency, cost, errors and reviewer decisions without exposing unnecessary content in logs.

**AI-05 [P0]** Automated simple acknowledgments are opt-in, template-bound and can stop on human takeover, low confidence, opt-out or unsupported service. Respect provider rules and firm business hours.

**AI-06 [P1]** Remote MCP for compatible Claude and ChatGPT clients exposes firm-scoped search, get, draft and permitted actions with standards-compatible authentication, fine-grained scopes, consent, revocation, auditing and client compatibility tests. Do not promise availability in a client until its current installation and authentication path works.

**AI-07 [P1]** Admin controls model/provider choice within supported offerings, spend limits, run review, approved knowledge versions and failure recovery.

**Acceptance:** Adversarial cross-firm, prompt-injection, revoked-user and stale-approval scenarios never cause unauthorized retrieval, external send or mutation. Every external action can be traced from user intent to provider outcome.

### 7.8 Reporting, billing and support

**OPS-01 [P0]** Dashboard shows real firm-scoped counts, unassigned and overdue work, response metrics and provider health. Show data freshness and exclude mock counts.

**OPS-02 [P0]** Define plans, seat/channel/usage entitlements, trial or assisted contract, metered AI and messaging cost exposure, and suspension behavior. At launch either integrate a supported billing provider with customer portal and payment recovery, or use a documented invoiced pilot plan with manual entitlement controls and explicit operational ownership. Never silently activate unpriced overages.

**OPS-03 [P0]** Support can diagnose tenant-safe technical metadata, queue failures and connection state. Access to firm content requires explicit, time-limited authorization and an audit entry. Publish contact/support and incident channels.

**OPS-04 [P1]** Customer usage dashboard, plan changes, invoices/receipts and automated dunning where supported.

## 8. Core data and system architecture

Keep the existing Next.js frontend and FastAPI backend as a modular application initially. The current staging direction is Neon Postgres/Auth with Render API and Vercel frontend; reconcile inherited Supabase staff auth, migrations, vectors and MCP paths before adopting one production identity and storage architecture. The fictional SQLite demo is disposable and cannot host real firm data. Async workers process provider events and outbound jobs. Composio manages supported third-party authorizations and calls; WhatsApp uses Meta's platform directly. The product must work when the AI model is unavailable.

| Entity | Required relationships and ownership |
| --- | --- |
| Organisation / Membership / RoleGrant | User may have multiple memberships; firm owns settings and grants |
| Contact / ContactChannel | Firm-owned identities; normalize phone/email; matching provenance |
| Enquiry / Matter / TaskLink | Firm-owned workflow and external reference with history |
| Conversation / Message / ReadState | Firm-owned channel/number, contact, assignment and provider event |
| Document / KnowledgeChunk | Firm and record access, source/version; vector namespace or equivalent firm filter |
| ProviderConnection / ResourceGrant | Firm, provider account, scope, approved resource and revocation state |
| ProviderEvent / Job / IdempotencyKey | Firm, provider ID, correlation, retry state and outcome |
| AgentRun / Approval / AuditEvent | Firm, actor, proposal version, decision and execution result |
| Subscription / UsageEvent | Firm, entitlement, period, units, cost and billing state |

**Migration invariant:** existing tables in apps/api/db/models.py and knowledge_private chunks are single-organisation oriented. The new membership lookup is only the first boundary; contacts, enquiries, jobs, provider events and retrieval remain pilot-wide. Plan schema migrations with backfill, scoped constraints and RLS policies; review every router, SQL query, job, vector search, object path and provider callback before enabling a second firm. Legacy SAK data and seeded demo records require a separately owned migration or isolation plan, never an implicit production backfill. Document downgrade/rollback and backup restore before migration.

**Provider event path:** verify signature → resolve firm from trusted provider identifier → persist raw event metadata and idempotency key → queue scoped work → update records → reconcile delivery/external IDs → expose state and audit. Acknowledge provider delivery only after durable receipt, subject to provider retry contract.

## 9. Security, privacy and operational requirements

**SEC-01** Threat model the tenant boundary, provider callbacks, OAuth state, token storage, uploads, AI tools, MCP and vendor support access. Test both horizontal and vertical privilege escalation.

**SEC-02** Apply TLS, managed secret storage, encryption at rest through the chosen infrastructure, least privilege provider scopes, rotation and revocation. Scan repo/history and environment examples for legacy URLs/IDs and possible credentials; rotate any real credentials discovered. Never infer a secret was exposed without evidence.

**SEC-03** Use RLS/database constraints where practical plus server authorization, signed/verified callbacks, CSRF/OAuth state protection, rate limits and abuse controls. Restrict CORS and webhook endpoints. Separate tenant IDs in every queue payload and structured log.

**SEC-04** Define retention, export, erasure requests, legal holds, subprocessors, AI provider data handling and incident notification procedures. Publish terms/privacy and a customer agreement appropriate to selected launch markets; obtain legal review rather than claiming compliance by design. Do not claim SOC 2, GDPR certification or legal practice compliance without actual assessment.

**SEC-05** Keep access, model/provider usage and content processing optional and transparent enough for firm administrators to make informed confidentiality decisions. Consent for recording or message automation follows applicable law and provider policy.

**REL-01** Durable jobs and dead-letter/replay tooling for webhooks, attachment processing, embeddings and outbound sends; explicit idempotency and reconciliation for at-least-once delivery.

**REL-02** Monitoring for API/worker uptime, webhook rejects, connection expiry, queue age, failed sends, provider rate limits, cost spikes and tenant-isolation failures. Alerts have an owner and runbook.

**REL-03** Scheduled backups with a tested restore to an isolated environment, documented recovery objectives agreed before paid general availability, and a tested incident workflow. Proposed first targets: 99.5% monthly app availability and recovery of a single-firm service incident within one business day; replace targets with measured, supportable commitments before publishing an SLA.

**REL-04** Accessibility target WCAG 2.2 AA for core flows; responsive desktop and mobile inbox; keyboard navigation, readable statuses and time-zone aware dates. Review with a real firm on typical hardware.

**REL-05** Cost controls by firm and provider for LLM calls, embedding, Composio, Meta conversations/templates, database/storage and workers. Rate limits and quotas fail predictably without losing inbound records.

## 10. Screens and experience inventory

| Area | First-release purpose |
| --- | --- |
| Marketing, pricing, trust and help | Explain fit, supported markets/providers, plan limits and support |
| Signup, invitation and firm switcher | Authenticate, select firm, show membership and setup progress |
| Onboarding wizard | Firm profile, team, services, channels, test events and go-live checklist |
| Overview and work queue | Ownership, due work, exceptions, metrics and source freshness |
| Contacts and enquiries | Search, detail, timeline, qualification, assignment and next action |
| WhatsApp inbox | Conversations, takeover, drafts, sends, templates and delivery |
| Matter overview and documents | Human-confirmed opening, linked work and permitted evidence |
| AI assistant and approvals | Authorized context, citations, draft/review/execute state |
| Integrations and health | Connect, select resources, verify, reconnect, disconnect and errors |
| Team, permissions and settings | Membership, routing, services, knowledge, retention and audit |
| Billing, usage and support | Plan/limits or invoiced status, costs, help and export request |

Loading, empty, unauthorized, disconnected, stale and retry states are part of each relevant screen. Never label a static integration card “connected.”

## 11. Build plan from code to launch

Each stage ends with merged code, migrations, tests, setup/runbook updates and a demonstrated gate. Push coherent working increments to the Counsel Standard repository as development proceeds. Protect production changes with review and an explicit release record.

### Stage 0 — Repository baseline and decisions

- Inventory routes, models, migrations, prompts, UI, jobs, tests, fixtures, environment variables and third-party calls. Map pilot behavior to requirements and mark mock or dead paths.
- Establish product ownership of the new repo, issue/PR convention, CI, branch protections, dependency and secret scanning. Remove or clearly isolate SAK/Alder identifiers and old deployment defaults.
- Choose launch geography, initial firm segment, hosting/data region, domain, support channel, billable unit and the first two design partner workflows.
- **Gate:** clean local boot from documented examples; baseline lint, typecheck, API tests and build recorded with known failures; no production secrets committed.

### Stage 1 — Infrastructure and tenant foundation

- Validate the dedicated Neon/Render/Vercel staging guide with isolated fictional data, then create separate Counsel Standard production resources for database/auth/storage, app/API/worker hosting, secrets, observability and email. Configure DNS, OAuth redirect domains and backups; resolve inherited Supabase paths before customer onboarding.
- Implement firm membership, role grants, workspace selection, schema migration/backfill, RLS and tenant-safe APIs, search, vectors, storage, jobs and audit. Replace hard-coded single-firm configuration.
- **Gate:** automated and manual two-firm isolation, access-revocation, backup restore and migration rollback exercises pass before any real customer data.

### Stage 2 — Usable CRM and onboarding

- Build real firm settings, invitations, service/routing configuration, contacts, enquiries, follow-ups, minimal matter opening, dashboard and website form.
- Replace placeholder connection/status metrics, create onboarding wizard and demo workspace isolation. Provide empty-state guidance and a firm-level export path.
- **Gate:** new owner and staff member can create a firm, receive a test website enquiry, assign and progress it, open a matter and export sample data without developer intervention.

### Stage 3 — Real provider onboarding and inbox

- Create and verify Counsel Standard Meta developer/business setup; complete necessary app review and WhatsApp embedded signup prerequisites. Implement per-firm number onboarding, webhooks, durable events, inbox, send policy, delivery state and reconnect.
- Set up Composio and per-firm Asana/SharePoint OAuth, resource selection, task/document operations, health, revocation and reconciliation. Instrument provider quotas and failures.
- **Gate:** two separate test firms connect their own eligible assets and complete inbound, staff reply, task/document and disconnect/reconnect journeys; spoof/replay/failure tests pass.

### Stage 4 — AI and controlled automation

- Replace pilot-specific prompts and retrieval with approved firm knowledge, authorization-aware tools, citations, drafts, approval/version checks and run history. Enable simple opt-in acknowledgments with takeover.
- Verify cost ceilings, model outage behavior and adversarial tests. Remote MCP and email stay behind separate release gates if not verified.
- **Gate:** authorized summarization and drafting work on real pilot data; injection, stale proposal and cross-firm attempts fail; human-reviewed external action is traceable.

### Stage 5 — Commercial and launch readiness

- Publish marketing site, pricing/eligibility, privacy/terms, support, onboarding guide, status/incident process and accurate feature claims. Configure billing or a deliberate invoiced pilot with entitlement enforcement.
- Run security review, accessibility checks, load and queue-failure drills, restore drill, production-like setup rehearsal and user acceptance with design partner firms.
- **Gate:** all P0 requirements have recorded evidence, operational owner and known limits. A firm can onboard, operate and receive support without a developer changing shared config.

### Stage 6 — Controlled release and ongoing work

- Invite a small set of firms; migrate only consented data after preview. Observe adoption, channel coverage, response times, queue age, AI cost and provider failures daily in early pilots.
- Resolve blocking issues and refine onboarding before general availability. Add Gmail/Outlook, MCP and deeper matters only after their specific gates pass and customers demonstrate demand.
- **Gate for public launch:** at least two independent firms have completed real onboarding and a sustained supported workflow; no unresolved critical isolation/security issues; support, incident and billing processes work.

## 12. Verification and release evidence

| Test area | Required evidence |
| --- | --- |
| Repository baseline | npm run lint, npm run typecheck, npm run test:api, npm run build; npm run test:ui for changed user journeys, with failures recorded and fixed |
| Tenant security | Cross-firm API, RLS, vector, file, webhook, queue, cache, realtime and AI/MCP tests; revoked access and overlapping identifiers |
| Integrations | Real sandbox/test provider authorization, callback verification, revoked/expired credentials, retries, quotas, duplicate and ambiguous outcomes |
| AI | Approved/denied action matrix, citations, prompt injection, content permission checks, human takeover and cost limits |
| Operations | Backup restore, deploy/rollback, alert firing, queue recovery, export/deletion request and support access audit |
| Customer acceptance | Owner, intake staff and lawyer complete the critical path unaided; capture friction, errors and observed time to value |

Every requirement moves through proposed → implemented → verified in staging → verified with a real firm → released. Log evidence, environment, date, owner and known limitations; never convert a mock test into a live-connection claim.

## 13. Dependencies, decisions and risks

| Item | Decision or mitigation required |
| --- | --- |
| Launch country and legal terms | Select initial markets and obtain appropriate advice on privacy, communications, retention and legal-sector obligations |
| Meta eligibility | Business assets, app review, embedded signup, verified number, templates, country availability and platform policy may delay launch; stage website intake first |
| Composio coverage | Validate exact Asana/SharePoint/Gmail/Outlook scopes, OAuth and callback behavior against a real firm account; keep direct-provider contingency for missing operations |
| Hosting and data region | Confirm region, backups, subprocessors, encryption and data handling before confidential customer intake |
| Billing | Decide initial price, seat/channel/AI allowances and invoiced pilot vs supported subscription provider before quoting customers |
| Migration ownership | Decide whether any SAK data can legally and technically move; otherwise start with empty firms and synthetic demo data |
| Email and MCP | Verify actual provider/client compatibility and security before assigning launch claims or dates |
| Customer commitments | Define working hours, support owner, incident response and achievable SLA based on measured operation |

## 14. Definition of done

A requirement is done when its UI/API/worker paths enforce the firm boundary and permissions; real service behavior matches the claim; failure and empty states are usable; security/privacy and accessibility implications are reviewed; automated tests cover critical behavior; documentation and runbooks are current; and an owner records acceptance evidence. The product is sellable when all P0 gates, commercial terms, real-firm onboarding and support operations are complete, not when the screens alone look finished.
