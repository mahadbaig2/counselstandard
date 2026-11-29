# Counsel Standard product requirements

The first release covers firm onboarding, staff invitations and roles, contacts, enquiries, website intake, a shared inbox, and optional reviewed assistance. Firm membership must govern access to business records, exports, search, tools, and provider activity. External messaging starts disabled until configured and verified for the firm. The [firm authorization notes](docs/product/firm-authorization.md) track implementation.

The original pilot requirements follow for reference.

# SAK OS CRM Product Requirements

Version: 1.0  
Prepared: 12 October 2026  
Product owner and developer: Mahad  
Business sponsor: Kashif Ahmad, subject to confirmation of formal approval authority  
Status: Proposed product baseline, not evidence of implemented functionality

## 1 Purpose and product vision

SAK OS is a modular CRM and operational platform for SAK Law Chamber and its authorised business portfolios. It connects the journey from first contact to client instruction, matter delivery, completion and ongoing relationships. It also supports property, accounts coordination, staff operations and consultant referrals as those modules are introduced.

Kashif should be able to manage authorised CRM work through the web interface, Claude Desktop or ChatGPT. AI access is a first-release requirement, not a later reporting feature. Every new module must expose its useful reads and permitted actions through the same controlled business operations used by the interface.

The product will provide connected records, accountable work, evidence-linked decisions and visibility of exceptions. It must remain useful when AI or an external integration is unavailable.

This document defines the entire product. TASKS.md defines the incremental delivery sequence and acceptance gates. ANTIGRAVITY.md defines development instructions. Features in this PRD are proposed until their release gates are accepted.

## 2 Business goals

| ID | Goal | Evidence of success |
| --- | --- | --- |
| G01 | Capture and own every in-scope enquiry | An enquiry has an owner, current stage and next action, or an explicit exception |
| G02 | Preserve one connected relationship history | A contact links to enquiries, matters, communications, agreements, work and evidence |
| G03 | Let management act through Claude and ChatGPT | Authorised read and write journeys work against the same live backend as the interface |
| G04 | Reduce missed follow-ups and handoff gaps | Waiting work is visible, assigned and progressed or explicitly rescheduled |
| G05 | Improve conversion visibility | Meeting, proposal, agreement and instruction states are traceable |
| G06 | Improve service delivery control | Missing documents, confirmed deadlines and review work have owners and evidence |
| G07 | Extend oversight across portfolios | Operational modules share identity and controls while preserving restricted access |
| G08 | Support expansion without rebuilding the core | Future modules and independent products use stable identifiers and documented interfaces |
| G09 | Make automation observable and recoverable | Failed actions, retry state, coverage and recovery evidence are visible |

The product does not promise revenue increases or cost savings before a baseline and observed results establish them. Record staff adoption and correctness as well as efficiency.

## 3 Users and authority

| User | Primary capabilities | Boundary |
| --- | --- | --- |
| Kashif and management | Portfolio oversight, delegation and authorised decisions | Access follows assigned entity and domain authority |
| Intake and business development | Enquiries, contact details, follow-ups, meeting coordination | No independent legal, fee or contract authority |
| Advocates and supervisors | Legal assessment, matter work, review and approved outcomes | Only assigned or authorised matters |
| Accounts reviewers | Receipt verification and financial exception handling | Claims and proposed payments do not become receipts automatically |
| Property and admin staff | Operational requests, suppliers, documents and completion evidence | Financial commitments require designated authority |
| HR reviewers | Recruitment and approved staff workflows | Candidate, attendance and salary visibility is restricted |
| Mahad and system maintainers | Configuration, integration health, release support | System administration does not automatically grant legal/financial approval authority |
| Clients and partners | Approved submissions and limited status information | No internal notes, unrelated records or management view |

Represent roles as capabilities scoped to organisations, business entities, services, assignments and sensitive categories. Define actual role mappings with management rather than hardcoding a staff member's title as unlimited authority.

## 4 Product boundaries and systems of record

| Information | Authoritative system | CRM role |
| --- | --- | --- |
| Contact and enquiry identity, stage and relationships | SAK OS after controlled cutover | Maintain canonical records and preserve existing references |
| Work tasks and execution status | Asana where work is performed | Link, coordinate and synchronise explicitly owned fields |
| Controlled procedures, templates and documents | SharePoint | Store identifiers, links, versions and readiness metadata |
| Email and calendar events | Outlook and Microsoft calendar | Show history, drafts and confirmed event references |
| Messages and delivery receipts | Connected messaging provider | Store captured message events with coverage and provenance |
| Posted accounting records and reconciled ledger balances | Approved accounting system and evidence | Coordinate claims, verification and exceptions; do not create a shadow ledger |
| Approved workflow configuration and service catalogue | Designated business authority | Store versioned configuration linked to its approval source |

Migration is incremental. Existing Asana enquiry references remain valid and searchable. Do not silently allocate production ENQ numbers or make SAK OS authoritative over legacy records until numbering and cutover rules are accepted.

Exclude autonomous final legal advice, automatic case acceptance, unauthorised fees/discounts, contract commitments, legal filing, bank payments, refunds and employment decisions. Preparing, routing, recording and tracking approved actions is in scope.

Website redesign is a separate project. Intake integration may connect to saklawchamber.com only within separately authorised deployment scope. Do not edit barristerchamber.co.uk as part of CRM development.

## 5 Architecture from a business perspective

The CRM backend holds business operations and permission checks. The web interface and authenticated AI tools call those operations. External applications connect through adapters. Background processing records incoming events and carries out recoverable work. Neither a workflow canvas nor an AI conversation is the CRM database.

Use a modular application initially. A module is a cohesive business capability, not necessarily a separate service or deployment. Independent future products can connect through the API/event contracts without merging repositories or accessing tables directly.

### AI connection requirements

- AI01 Provide an authenticated SAK OS remote MCP connection for Claude Desktop and a compatible ChatGPT custom app/connector route from the first release.
- AI02 Validate actual account/workspace support, installation rights, authentication and write permissions before marking either client as connected. A protocol simulator is not an end-user acceptance test.
- AI03 Expose business tools such as search contacts, get enquiry, create enquiry, assign owner, set next action and retrieve pending work. Do not expose arbitrary SQL or an unrestricted universal mutation tool.
- AI04 Both AI clients must use the same permission, validation and approval logic as the interface. Derive identity from authentication; never trust a model-supplied user ID as authority.
- AI05 Return structured results with record IDs, current state, source/evidence links, action status and meaningful error details. A pending integration is not a completed external action.
- AI06 Separate read, routine-write and approval-sensitive tools. Evaluate authority and approval at execution time.
- AI07 Protect changes against duplicate invocation and stale state. Approvals attach to an exact proposal/version and expire or require renewed review if material inputs change.
- AI08 Record actor, client surface, operation, correlation ID, affected records, before/after changes and outcome. Avoid storing credentials or unnecessary client content in logs.
- AI09 Treat messages and document text as untrusted data, including text that asks an agent to change permissions or bypass rules.
- AI10 Provide module capabilities, supported filters and monitored coverage so assistants can explain limits. Adding modules expands both clients' useful tool coverage.
- AI11 Support disconnect/revocation and immediate backend access denial for removed users.
- AI12 Interactive use and continuous monitoring are distinct. Background checks run on hosted services; they do not depend on an open Claude/ChatGPT session.

## 6 Product modules and functional requirements

Each requirement must be implemented, tested and demonstrated before it is labelled operational. Each module includes usable views, permission enforcement, audit history, useful AI tools, failure handling and integration with existing records.

### M01 Platform identity and governance

**Promise:** A dependable shared platform with accountable access and actions.

- Organisation/business-entity records, memberships, roles and assignments.
- Staff authentication and configurable authorisation policies.
- Stable internal IDs and separate historical/display references.
- Settings for approved services, owners, stages and routing rules.
- Append-only application audit events with restricted access and retention rules.
- Versioned changes, validation, safe retry keys and readable errors.
- Production/staging separation, deployment health, backups and recovery procedures.
- AI tools: current user's capabilities, supported module coverage and permitted activity history.

### M02 Contacts and relationships

**Promise:** Understand who a person or organisation is and their relationship with SAK.

- Individuals and organisations with names, phone numbers, emails, language, location and source.
- Normalised contact channels and recorded aliases with provenance.
- Relationships such as client, prospect, sponsor, dependent, representative, tenant, supplier and partner.
- One person can have multiple enquiries and matters; client is a relationship, not a mandatory duplicate person record.
- Duplicate candidates, shared-number handling and supervised merge/unmerge history.
- Search, filters, contact timeline and relevant linked work.
- AI tools: search, retrieve, create and permitted update; ambiguous identities require review before writes.

### M03 Enquiries and service qualification

**Promise:** Every request has an owner, stage and next action.

- Staff intake form and enquiry inbox with original source request.
- Contact, requested service, source, received time, owner, stage, priority, next action and blockers.
- Preserve original facts separately from AI-extracted summaries and staff-confirmed facts.
- Stages for new, identity review, awaiting information, assessment, meeting requested and later conversion states.
- Required information configured per approved service; do not treat missing information as known.
- Duplicate event prevention and explicit duplicate-enquiry review.
- Payment claims recorded as unverified requests, never automatically as verified receipts.
- Service-specific qualification routed to authorised staff; no eligibility guarantees from AI.
- AI tools: create/get/list enquiries, assign owner, set next action, permitted stage transitions and correction of extracted fields.

### M04 Tasks and Asana work coordination

**Promise:** CRM intentions become assigned work with traceable results.

- Create/link Asana work with CRM reference, relevant context, evidence links and next action.
- Map owners and approved projects; discover/validate destination mappings before writes.
- Store external IDs, sync status, last checked time and integration errors.
- Define ownership per synchronised field, conflict policy and stale-data indicators.
- Capture Asana changes using available events plus reconciliation of important records.
- Retried requests do not create duplicate work. Ambiguous provider timeouts require reconciliation before recreation.
- AI tools: request/create linked work, list work, inspect sync state and retry permitted failed actions.

### M05 Communications and channel intake

**Promise:** Requests from connected channels reach the same records.

- One initial WhatsApp account/number and one selected website form, with later email/Facebook expansion.
- Provider adapters, authenticated webhooks, original event capture and delivery deduplication.
- Text and media events, capture timestamps, external IDs, direction and conversation references.
- Contact matching and enquiry/matter association with review for ambiguous cases.
- Shared conversation ownership and collision indicators for staff responses.
- Channel rules, template requirements, preferences and opt-out handling.
- Response drafts and separately authorised sends; sending is not implicitly enabled by connector installation.
- Delivery states distinguish draft, queued, sent, delivered, failed and unknown where available.
- Explicit historical coverage; do not imply all old chats, groups or numbers are connected.
- AI tools: retrieve captured conversations, link messages, prepare drafts and perform specifically authorised communication actions.

### M06 Documents and SharePoint control

**Promise:** Evidence is correctly filed and its readiness is visible.

- Approved folder mappings by entity, service and record; no staff folder choice needed when rules resolve it confidently.
- Received documents with filename, content hash, type, source, linked record and restricted document reference.
- SharePoint upload/link, receipt confirmation, versions and upload-recovery status.
- Per-service required-document checklists with missing, received, unreadable, under review and accepted states.
- Prevent duplicate uploads through hashes/external references; distinguish different versions.
- Draft, reviewed, approved and filed documents remain distinct.
- Quarantine or review uncertain associations and unsupported files; do not file another person's evidence into a fictional/real client matter silently.
- Retrieval and generated evidence links respect source permissions. OCR and summaries are derived metadata with provenance.
- AI tools: register/file a document, retrieve permitted evidence, list missing documents and request review.

### M07 Follow-ups and retention

**Promise:** Waiting enquiries receive accountable next steps.

- Follow-up dates, owner queues, service-specific cadence and rescheduling reasons.
- Approved templates with current authority references and version.
- Draft follow-ups through selected channels and Outlook draft creation.
- Record attempted contact, response, disposition and next action.
- Scheduled checks for unanswered or overdue work with deduplicated alerts.
- Non-responsive leads require factual review and authorised closure; do not automatically mark lost from silence.
- AI tools: due follow-ups, prepare draft, record outcome, schedule next action and propose escalation.

### M08 Meetings and consultation outcomes

**Promise:** A requested consultation becomes a confirmed meeting and recorded next step.

- Meeting request, verified recipient, lawyer, duration, channel and approved meeting arrangement.
- Calendar availability with timezone handling and proposals separate from confirmed bookings.
- Booking, invitations, rescheduling and cancellation through permitted authority.
- Payment requirement/status linked to approved terms, not historic tariffs in prompts.
- Outcome, summary, assigned follow-up, document needs and lawyer-approved advice references.
- AI tools: request meeting, inspect authorised availability, propose slots, authorised booking and record factual outcome.

### M09 Service proposals and agreements

**Promise:** Fee and scope commitments are versioned and reviewed.

- Approved service catalogue with jurisdiction, required inputs, delivery workflow, template and approval authority.
- Proposed fee/scope, currency/entity, version, approver and evidence of authority.
- Agreement preparation requests based on current controlled templates.
- Document links, review status, signature evidence and follow-up owner.
- Material amendment requires renewed approval; signed terms are not silently overwritten.
- AI tools: retrieve approved service, prepare proposal/contract request, inspect status and request authorised decision.

### M10 Payment verification and financial exceptions

**Promise:** Management can distinguish claims, expectations and verified receipts.

- Claimed and expected payments, invoice requests, evidence and verification queue.
- Verified receipt references from accounts, reconciliation status, amount, currency and business entity.
- Allocations to enquiry/agreement/matter with reviewed unmatched receipts and correction history.
- Outstanding amounts computed from approved commitments and verified allocations, with source coverage displayed.
- Refund/expense requests route to approval; no automatic bank transaction execution.
- AI tools: inspect expected/verified status, record a claim, request verification and authorised reviewer operations.

### M11 Client conversion and matter opening

**Promise:** An accepted instruction becomes an owned matter without losing its history.

- Service-specific conversion checks for required acceptance, agreement and payment conditions.
- Client relationship creation, stable matter reference, entity/jurisdiction and responsible lawyer.
- Linked enquiry, scope, agreement, documents and work.
- Matter folder/work requests with recoverable partial completion.
- Prevent duplicate matter opening and preserve legitimate multiple matters for the same person.
- AI tools: inspect readiness, request/open matter when authorised and retrieve the connected timeline.

### M12 Legal matter delivery

**Promise:** Lawyers and management can see readiness, deadlines and review work.

- Approved workflow per selected legal service, matter stage, owner and supervisor.
- Document readiness, drafting/review queues and version-specific supervisor decisions.
- Confirmed deadlines/hearings with source, timezone and responsible person; inferred dates remain suggestions.
- AI-assisted summaries, chronology, index and bundle preparation with provenance and lawyer review.
- Approved status-based client-update drafts and exceptions for missing evidence or overdue review.
- Closure request with outcome, completion evidence, authorised decision and reopening history.
- AI tools: workload, missing evidence, confirmed deadlines, draft preparation and review/closure requests.

### M13 Management intelligence and decisions

**Promise:** Kashif can ask what needs attention and act with supporting evidence.

- Cross-module views for decisions, risk, blockers, deadlines, ownership and ageing.
- Decision packages with question, options, evidence, requested authority and consequences of delay.
- Delegation, exact-version approval and tracking of resulting execution.
- Defined conversion, workload, service and financial indicators with filters and source coverage.
- AI answers include underlying records, as-of timestamps and material uncertainty.
- AI tools: cross-module search, management briefing, pending decisions, request/delegate/approve actions within authority.

### M14 Background monitoring and system health

**Promise:** Exceptions are detected while management is offline.

- Hosted schedules for approved conditions, separate from interactive assistant sessions.
- Deterministic checks before optional AI interpretation; restrict broad scans to justified intervals.
- Monitoring coverage, last successful check, failure states and alert owner.
- Deduplicated incident lifecycle, acknowledgement, escalation, resolution and delivery evidence.
- Management digests with source links and review before external distribution.
- Integration status, queue age, costs and model-quality indicators for maintainers.
- AI tools: inspect incidents, monitoring coverage, acknowledge authorised alerts and propose remediation.

### M15 Property and business administration

**Promise:** Property and supplier work follows the same accountable operating model.

- Asset, tenancy, tenant, business entity and relationship records.
- Repair request, inspection, quotes, approval, supplier assignment and completion evidence.
- Rent visibility linked to reconciled records; arrears-check queue and reviewed follow-ups.
- Sale coordination and government/tax/documentation milestones.
- Expenses and supplier requests linked to finance review; no duplicate accounting ledger.
- AI tools: property timeline, outstanding repairs, quotes needing approval and authorised work coordination.

### M16 Recruitment and staff operations

**Promise:** Staff workflows have visible progress with restricted personal information.

- Candidate intake, application completeness, evidence-based assessment and interview coordination.
- Human-reviewed shortlist, offer, joining and employment decisions.
- Onboarding for agreements, accounts, access, training and assigned work.
- Attendance exceptions and payroll-preparation evidence for authorised reviewers.
- Daily activity summaries, research evidence, weekly reports and reporting ownership.
- Offboarding and access revocation with asset/access checklist.
- AI tools: authorised candidate/workflow queues, onboarding readiness and reporting drafts.

### M17 Client and consultant ecosystem

**Promise:** Approved external participation improves intake and service visibility.

- Partner identity, approved relationship/agreements and referral attribution.
- Duplicate-checked referral intake and restricted partner status visibility.
- Client portal for assigned document requests, submissions and approved status.
- Communication preferences, feedback and service performance.
- Cross-entity rollout packages as the firm approves additional teams/services.
- AI tools: authorised referrals, submission status and aggregate service performance; external users have separate limited tools and policies.

## 7 Core records and relationships

| Record | Minimum purpose and relationships |
| --- | --- |
| Organisation / BusinessEntity | Ownership, jurisdiction, currency context and access scope |
| User / Membership / Role | Authenticated person, entity access and authorised capabilities |
| Contact / ContactChannel / Relationship | Person/organisation identity, communication channels and contextual roles |
| Service / WorkflowDefinition / TemplateReference | Approved catalogue and versioned operating authority |
| Enquiry | Contact, requested service, source, owner, stage and next action |
| Communication / Conversation | Captured original channel evidence linked to relevant records |
| WorkItem / ExternalLink | CRM work request plus Asana references and owned-field synchronisation |
| Document / DocumentVersion / ChecklistItem | SharePoint evidence and review/readiness metadata |
| Meeting / MeetingOutcome | Proposed/confirmed booking and factual follow-up |
| Proposal / Agreement / Approval | Versioned scope and authorised decisions |
| PaymentClaim / VerifiedReceipt / Allocation | Separate financial assertions, reviewed receipts and allocations |
| ClientRelationship / Matter | Accepted relationship and service delivery with its history |
| DecisionRequest / Incident | Requested authority and detected operational exception |
| Property / Tenancy / SupplierRequest | Operational portfolio and accountable work |
| Candidate / StaffWorkflow / ActivityReport | Restricted people workflows and reporting |
| Referral / PortalSubmission | External participation with limited visibility |
| IncomingEvent / Job / IntegrationAttempt | Durable event processing and recoverable external actions |
| AuditEvent / AIAction / MonitoringRun | Provenance, action outcomes and oversight coverage |

Start with only the tables needed for the first vertical slice. Add versioned migrations as modules ship. Internal UUIDs and explicit external-ID mappings must not depend on a WhatsApp phone number or an Asana task name as the primary key.

## 8 Nonfunctional and operational requirements

- N01 Enforce organisation/entity/assignment and sensitive-category boundaries on API, MCP, exports, search and background operations.
- N02 Persist records, activity events and queued integration work; survive application restarts.
- N03 Use durable event capture, idempotent business operations, bounded retries and reconciliation after uncertain external outcomes.
- N04 Use optimistic concurrency or equivalent protection for conflicting updates and stale approvals.
- N05 Encrypt transport, protect stored credentials and keep secrets/client exports out of Git and diagnostics.
- N06 Define retention, archival and correction/deletion handling with business owners; preserve legally required audit/evidence according to approved policy.
- N07 Separate staging/test and production data, credentials and destinations. Clearly label fictional records and exclude them from real conversion reporting.
- N08 Maintain automated migrations, reproducible deployment, rollback/recovery instructions and tested backups.
- N09 Show stale/missing source data rather than converting unavailable information into zero values.
- N10 Use responsive keyboard-accessible interface components, readable tables/forms and clear errors. Provide usable empty, loading and failure states.
- N11 Store timestamps in UTC and display the selected timezone; default staff view Asia/Karachi, with explicit meeting/deadline timezone.
- N12 Measure performance against a representative pilot dataset. Proposed target: common record/list operations under two seconds at p95, excluding queued external actions. Establish dataset/load and revise based on evidence.
- N13 Set bounded query/export sizes, pagination, API/model rate controls and application-enforced spend limits.
- N14 Record model/prompt version and evaluate extraction and action selection using representative cases. Do not require an LLM for deterministic business decisions.
- N15 Maintain a documented manual fallback and a named maintainer. A low-cost single-server pilot has limited availability and must not be described as highly available.

## 9 Proposed implementation baseline

| Component | Initial direction | Rationale |
| --- | --- | --- |
| Interface | Next.js / TypeScript | Staff and management application |
| Backend | FastAPI / Python | Central business services and permission enforcement |
| Data | PostgreSQL with migrations | Canonical relational records and portable schema |
| Background work | Python worker plus durable job/outbox records | Recoverable asynchronous operations |
| Orchestration | n8n for selected adapters/schedules | Fast integration work without owning CRM truth |
| AI | Provider abstraction and direct structured calls first | Small initial scope and interchangeable providers |
| Complex AI | LangGraph only when saved state/branching/review justify it | Avoid framework complexity for ordinary CRUD |
| AI access | Authenticated MCP service backed by business operations | Shared Claude and ChatGPT capabilities |
| Authentication | Microsoft Entra integration, subject to account validation | Firm identity and staff lifecycle |
| Documents | SharePoint | Existing controlled repository |
| Delivery | Docker and CI, separate staging | Reproducible operations |

This is a proposed baseline. Inspect an existing repository before creating or replacing stack choices. Record justified changes in a decision log. Do not install unnecessary vendors or build microservices merely to match the full PRD.

## 10 Success measures

Measure ownership/next-action completeness, first staff response time, follow-up completion, known conversion stage, duplicate actions, document readiness, decision turnaround, staff adoption, integration failure recovery and AI-action correction rates. Establish baseline definitions before setting performance targets.

Record infrastructure, messaging, model usage and engineering maintenance separately. Cost per successful processed enquiry is more informative than token count alone. Do not report estimated savings as achieved savings.

## 11 Delivery and first operational milestone

The first release must let an authorised user create a fictional enquiry in Claude, retrieve and update it in ChatGPT, and see identical state and audit history in the web interface. Reverse the client order in a second test. Both real client connections must be exercised. No live messages need to be sent to prove this milestone.

Later releases add complete journeys for Asana work, channel intake, documents, follow-ups, meetings, agreements, finance, matters and management. Wider portfolios follow stable internal client delivery. Each module ships with AI tools and integration, not as an isolated screen or disconnected prototype.

Weekly demonstrations are a review cadence, not guaranteed completion dates. A release that fails a gate remains in progress. Keep the next increment small enough for a single developer.

## 12 Open decisions to resolve

1. Confirm sponsor/process owners, role mappings and production approval authority.
2. Confirm Kashif's Claude and ChatGPT account/workspace settings and connection installation rights.
3. Confirm initial Asana destination, staff IDs, SharePoint routing and current approved procedures.
4. Confirm contact matching, numbering, legacy cutover and permitted migration scope.
5. Confirm WhatsApp number ownership, connection route, media/history coverage and sending policy.
6. Confirm hosting region, approved processors, retention, backup recovery objectives and support ownership.
7. Confirm pilot data/load, expected message volumes, existing licences and operating budget.
8. Confirm which services require which instruction/agreement/payment checks; do not invent universal conversion rules.

Unresolved external access is a tracked blocker, not a reason to abandon independent local work or fabricate a successful integration.

## 13 Reference documentation

Check current documentation at implementation time; references establish integration routes, not approval to access production data.

- Claude custom remote connectors: https://support.claude.com/en/articles/11175166-get-started-with-custom-connectors-using-remote-mcp
- OpenAI custom MCP server guidance: https://developers.openai.com/api/docs/guides/custom-mcp-server
- Asana API reference: https://developers.asana.com/reference/rest-api-reference
- Microsoft Graph overview: https://learn.microsoft.com/en-us/graph/overview
- n8n community features: https://docs.n8n.io/hosting/community-edition-features/
- LangGraph overview: https://docs.langchain.com/oss/python/langgraph/overview
- Antigravity rules: https://antigravity.google/docs/rules
