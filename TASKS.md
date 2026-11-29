# Counsel Standard delivery sequence

Start with baseline verification and tenant authorization. Next, carry organization ownership through core records and shared operations, then ship onboarding, provider connections, WhatsApp, firm knowledge, and launch operations. Keep onboarding gated until two-firm isolation is verified across the CRM and its supporting services. See [firm authorization and release gaps](docs/product/firm-authorization.md).

The original pilot milestones follow for reference.

# SAK OS Build Tasks and Acceptance Gates

Version: 1.0  
Prepared: 12 October 2026  
Delivery owner: Mahad  
Status: Planning baseline; no implementation or acceptance is marked complete

## How to use this plan

Build one complete vertical slice at a time. Review a demonstrable increment at the end of each working week. These milestones are a sequence, not fixed launch commitments; split larger milestones across weekly increments rather than declaring incomplete work operational. P00 and the narrow P01 slice are the first-week target. Both real Claude and ChatGPT connections are mandatory in that first accepted release.

Each milestone has implementation tasks, automated gates and manual gates. Implementation complete is not release acceptance. Manual acceptance requires Mahad or the named process owner to review and record a decision. The development agent must not tick reviewer acceptance on their behalf.

Use `[ ]` for incomplete and `[x]` only with supporting evidence. Describe blocked checks in the evidence record and leave their acceptance checkbox unchecked. A fake adapter can pass a CI test but cannot pass a real provider/client connection gate. Do not mark a missing credential as a tested integration.

For each milestone create `docs/releases/<milestone-id>.md` with: scope; PRD requirement IDs; environment/build/commit; implemented work; actual automated commands/results; manual scenario/evidence; actor/client/account used; reviewer decision; limitations/blockers; rollback/fallback; next increment. Avoid credentials and unnecessary client information.

## Repeated definition of done

- [ ] Shared backend operations power the UI and permitted AI tools.
- [ ] Entity/role/assignment permissions are enforced on all surfaces.
- [ ] Existing records/IDs and launched modules remain integrated.
- [ ] Original facts, inferred/extracted data and approvals remain distinguishable.
- [ ] Changes are persisted, versioned where needed and auditable.
- [ ] Repeated actions and retries do not duplicate business/external work.
- [ ] Loading, empty, failure and blocked states are usable.
- [ ] Required automated checks pass with recorded output.
- [ ] Actual manual journey is reviewed and accepted.
- [ ] External/live operations remain within expressly authorised scope.
- [ ] Runbook, migration/deployment instructions and capability coverage are current.

Use this list separately in each milestone evidence file; the master list is a template, not one global sign-off.

## Dependency and release map

| Milestone | PRD modules | Prerequisite | Complete demonstration |
| --- | --- | --- | --- |
| P00 Access and product foundations | M01 | None | Agree authority and prove the required connection routes before building around them. |
| P01 Core CRM with Claude and ChatGPT | M01 M02 M03 | P00 | Manage one enquiry through the interface and both AI clients against the same persistent backend. |
| P02 Asana work execution | M04 | P01 | A CRM next action becomes one assigned Asana task with visible result and recoverable failure. |
| P03 WhatsApp and website intake | M05 M03 | P02 | New requests enter the same enquiry process with original evidence and no repeated work. |
| P04 SharePoint evidence and document readiness | M06 | P03 | Received evidence is filed to the correct record and missing information is visible. |
| P05 Follow-ups and communication drafts | M07 M05 | P04 | Staff can progress waiting enquiries with approved drafts and accountable next actions. |
| P06 Meetings and outcomes | M08 | P05 | A meeting request becomes a correctly confirmed booking and recorded follow-up. |
| P07 Services proposals and agreements | M09 | P06 | Commercial scope and agreement progress are versioned and reviewed. |
| P08 Payment verification | M10 | P07 | Payment claims and reviewed receipts have separate states and evidence. |
| P09 Instruction and matter opening | M11 | P08 | Accepted instructions become owned matters with complete links. |
| P10 Legal delivery for one service | M12 | P09 | A matter progresses through document readiness, drafting and lawyer review. |
| P11 Management decision centre | M13 | P10 | Management can query and resolve cross-module decisions with evidence. |
| P12 Background oversight and operations | M14 | P11 | Exceptions and briefings are recorded while interactive clients are closed. |
| P13 Property operations | M15 | P12 | One property repair progresses from request to evidenced completion. |
| P14 Expenses and supplier coordination | M10 M15 | P13 | Operational financial requests reach accounts with evidence and decision history. |
| P15 Recruitment and staff operations | M16 | P14 | Restricted candidate/onboarding journeys become accountable work. |
| P16 Client and partner participation | M17 | P15 | External users submit and receive only approved information. |
| P17 Migration scale and operational hardening | All modules | Incremental from P02; final gate after selected portfolio releases | Expand active data and workload without losing integrity or control. |

## First-week scope control

P01 is deliberately narrow: contact, enquiry, owner, next action, audit and both AI clients. Keep production sending, Asana creation, document upload, payments and legal output out of the first demonstration. They are subsequent complete milestones, not permanent exclusions from the product.

Suggested first-week order: verify account routes and repository on the first day; implement the persistent backend and authenticated enquiry operations; expose MCP reads/writes early; add the minimal UI; then complete real-client parity, permission, duplicate and restart checks. Fix failed gates before adding visual polish or unrelated modules.

Initial tool set: search contacts, create/get/list enquiries, assign owner, set next action, permitted stage update and activity/capability retrieval. Do not begin with a universal unrestricted update tool.

## Cross-cutting gate suites

| Suite | Required coverage | Applies |
| --- | --- | --- |
| AUTH | Unauthenticated denial; wrong entity/role/assignment; revoked user; exports and document links | Every milestone with records |
| PARITY | UI/API/MCP share validation and persisted state; actor/client audit provenance | Every accepted module |
| RETRY | Repeated command; duplicate event; worker restart; uncertain external outcome; bounded failure | Every side-effect journey |
| APPROVAL | Exact proposal/version; authority; stale input; no bypass through tool/task completion | Consequential workflows |
| DATA | Shared channels; uncertain identity; missing fields; source provenance; test-record exclusion | Relevant business modules |
| UX | Staff journey, keyboard/forms, empty/loading/error states and readable management view | Every user-facing release |
| OPS | Migration; restart; observable failures; restore; documented support/fallback | Initial release and material operational changes |

## Milestone checklists

### P00 Access and product foundations

**Business promise:** Agree authority and prove the required connection routes before building around them.

**PRD coverage:** M01  
**Prerequisites:** None

#### Implementation tasks

- [x] P00-T01 Inspect repository, preserve existing work and establish runtime commands and Git conventions.
- [x] P00-T02 Confirm pilot service, roles, authorised owners and numbering/cutover rules.
- [x] P00-T03 Validate Claude and ChatGPT account/workspace connector installation and write capabilities separately.
- [x] P00-T04 Define canonical data ownership, module boundaries and initial schema/contract conventions.
- [x] P00-T05 Confirm staging/production separation, secret management, hosting region and operating owner.
- [x] P00-T06 Create fictional fixtures, initial CI, environment example and decision log.

#### Automated checking gate

- [x] P00-A01 Run initial lint/type/build checks for the actual scaffold and record exact commands.
- [x] P00-A02 Validate configuration fails clearly for missing secrets and separates staging/production.
- [x] P00-A03 Exercise minimal MCP discovery/authentication with protocol tests; no unauthenticated business access.

#### Manual checking gate

- [x] P00-M01 Mahad reviews pilot scope, roles and open decisions.
- [x] P00-M02 Confirm actual Claude and ChatGPT connection route using the intended accounts; record blockers separately.
- [x] P00-M03 Verify fictional fixtures and no production-number allocation or live communication.

#### Release acceptance

- [x] P00-R01 Record automated and manual evidence in `docs/releases/P00.md`.
- [x] P00-R02 Reviewer records acceptance or an explicit failed/blocked decision; do not infer approval.
- [x] P00-R03 Update supported UI/Claude/GPT capabilities, known limitations and operating runbook.
- [x] P00-R04 Confirm earlier accepted journeys remain usable before expanding scope.

### P01 Core CRM with Claude and ChatGPT

**Business promise:** Manage one enquiry through the interface and both AI clients against the same persistent backend.

**PRD coverage:** M01 M02 M03  
**Prerequisites:** P00

#### Implementation tasks

- [x] P01-T01 Implement users/memberships, contact records, channels, enquiry schema and migrations.
- [x] P01-T02 Implement backend services for contact search, enquiry creation, assignment, next action and allowed stage updates.
- [x] P01-T03 Build intake form, inbox, filters, enquiry detail and original-request/activity views.
- [x] P01-T04 Implement per-user permissions, validation, concurrency version and append-only application audit events.
- [x] P01-T05 Implement idempotent writes and duplicate-candidate review for shared channels.
- [x] P01-T06 Expose scoped MCP read/write tools backed by the same services; add capability discovery and evidence references.
- [x] P01-T07 Deploy the narrow slice to staging with persisted data and a supported staff login.
- [x] P01-T08 Write development, deployment and recovery instructions for the initial database/application.

#### Automated checking gate

- [x] P01-A01 Run create/read/update journeys through API and MCP and assert identical persisted state.
- [x] P01-A02 Verify unauthenticated, wrong-entity and insufficient-role requests cannot read or mutate records.
- [x] P01-A03 Repeat a create request and test stale updates; assert no duplicate creation or silent overwrite.
- [x] P01-A04 Test shared phone numbers, missing required fields, original versus extracted facts and audit provenance.
- [x] P01-A05 Run browser journey tests and prove persistence across application restart.
- [x] P01-A06 Validate migrations on clean database and existing fixture database.

#### Manual checking gate

- [ ] P01-M01 In real Claude, create a fictional enquiry; retrieve and update it in real ChatGPT; verify state in the UI.
- [ ] P01-M02 Reverse the client order and check actor/source/result audit entries and evidence links.
- [ ] P01-M03 Use a restricted account to confirm denied access in both AI clients and the UI.
- [ ] P01-M04 Mahad completes the staff journey without developer intervention and accepts the scope.

#### Release acceptance

- [x] P01-R01 Record automated and manual evidence in `docs/releases/P01.md`.
- [ ] P01-R02 Reviewer records acceptance or an explicit failed/blocked decision; do not infer approval.
- [x] P01-R03 Update supported UI/Claude/GPT capabilities, known limitations and operating runbook.
- [ ] P01-R04 Confirm earlier accepted journeys remain usable before expanding scope.

### P02 Asana work execution

**Business promise:** A CRM next action becomes one assigned Asana task with visible result and recoverable failure.

**PRD coverage:** M04  
**Prerequisites:** P01

#### Implementation tasks

- [x] P02-T01 Confirm approved project, staff mappings, task template and test destination.
- [x] P02-T02 Implement Asana adapter and durable external work request/outbox processing.
- [x] P02-T03 Create/link task with CRM reference, owner, due date, next action and evidence.
- [x] P02-T04 Persist provider IDs, mapping, sync status and last reconciled time.
- [x] P02-T05 Define field authority, conflict handling and webhook/reconciliation coverage.
- [x] P02-T06 Implement bounded retry and provider-timeout reconciliation before task recreation.
- [x] P02-T07 Add work panel, failure queue and permitted AI work/status/retry tools.

#### Automated checking gate

- [x] P02-A01 Test adapter request/response contracts and mapping failures with deterministic fakes.
- [x] P02-A02 Test duplicate delivery, worker restart and lost-response scenarios without duplicate tasks.
- [x] P02-A03 Test inbound task changes, stale state, conflict policy and reconciliation repair.
- [x] P02-A04 Verify work/retry tools require scope and audit every attempt.

#### Manual checking gate

- [x] P02-M01 Verify a ready fictional CRM enquiry automatically creates exactly one task in the approved Asana test destination and exposes its link.
- [x] P02-M02 Change permitted task status in Asana, reconcile and compare CRM display.
- [x] P02-M03 Simulate failed delivery, retry and verify exactly one task remains.
- [x] P02-M04 Confirm completing a task does not itself confirm payment, legal outcome or instruction.

#### Release acceptance

- [x] P02-R01 Record automated and manual evidence in `docs/releases/P02.md`.
- [ ] P02-R02 Reviewer records acceptance or an explicit failed/blocked decision; do not infer approval.
- [x] P02-R03 Update supported UI/Claude/GPT capabilities, known limitations and operating runbook.
- [x] P02-R04 Confirm earlier accepted journeys remain usable before expanding scope.

### P03 WhatsApp and website intake

**Business promise:** New requests enter the same enquiry process with original evidence and no repeated work.

**PRD coverage:** M05 M03  
**Prerequisites:** P02

#### Implementation tasks

- [ ] P03-T01 Validate actual WhatsApp authentication, number ownership, supported events/media and historical coverage.
- [x] P03-T02 Implement provider-neutral incoming event schema, signature validation and durable event capture. See `docs/releases/P03.md`; live Meta delivery remains a manual gate.
- [ ] P03-T03 Process text/media source events with source IDs, contact matching and enquiry association review.
- [ ] P03-T04 Connect one selected website form with service/source mapping, validation and abuse/rate controls.
- [ ] P03-T05 Implement staff entry fallback and explicit source/coverage labels.
- [ ] P03-T06 Add conversation ownership, message timeline and draft response view.
- [ ] P03-T07 Expose permitted AI conversation retrieval/linking/drafting tools.
- [ ] P03-T08 Document any separately authorised outbound send path; keep sending disabled unless approved.

#### Automated checking gate

- [ ] P03-A01 Reject invalid signatures and malformed/unbounded event payloads.
- [ ] P03-A02 Replay duplicate and out-of-order events; verify stable association and no repeated work.
- [ ] P03-A03 Test unknown/shared numbers, attachment failures, provider outages and suspicious message instructions.
- [ ] P03-A04 Test website duplicate submission, invalid fields, rate controls and failure recovery.
- [ ] P03-A05 Verify fake historical data is never displayed as live provider retrieval.

#### Manual checking gate

- [ ] P03-M01 Send an authorised test message from a controlled number and inspect event, record, owner and Asana work.
- [ ] P03-M02 Submit the approved staging website form and compare the resulting CRM enquiry.
- [ ] P03-M03 Ask Claude and GPT for the captured request and next action with source links.
- [ ] P03-M04 If either live input is unavailable, mark its gate blocked and demonstrate fallback without claiming channel completion.

#### Release acceptance

- [ ] P03-R01 Record automated and manual evidence in `docs/releases/P03.md`.
- [ ] P03-R02 Reviewer records acceptance or an explicit failed/blocked decision; do not infer approval.
- [ ] P03-R03 Update supported UI/Claude/GPT capabilities, known limitations and operating runbook.
- [ ] P03-R04 Confirm earlier accepted journeys remain usable before expanding scope.

### P04 SharePoint evidence and document readiness

**Business promise:** Received evidence is filed to the correct record and missing information is visible.

**PRD coverage:** M06  
**Prerequisites:** P03

#### Implementation tasks

- [ ] P04-T01 Confirm controlled procedure/templates and approved destination routing for the pilot.
- [ ] P04-T02 Implement document metadata, content hashes, version/source records and upload jobs.
- [ ] P04-T03 Create/resolve approved record folder and file documents with link propagation to CRM/Asana.
- [ ] P04-T04 Implement duplicate/version handling, unsupported/unreadable states and uncertain-association review.
- [ ] P04-T05 Build checklist and evidence views with draft/reviewed/approved/ filed distinctions.
- [ ] P04-T06 Expose permitted AI file/retrieve/checklist tools with source access checks.
- [ ] P04-T07 Implement partial-upload reconciliation and manual recovery runbook.

#### Automated checking gate

- [ ] P04-A01 Test folder routing, wrong entity/matter rejection and path/filename handling.
- [ ] P04-A02 Retry after upload timeout; assert no unintended duplicate or unrelated-folder write.
- [ ] P04-A03 Test same-content duplicates, changed versions and malicious/unsupported files.
- [ ] P04-A04 Verify permissions on metadata, downloads, AI retrieval and evidence links.
- [ ] P04-A05 Test checklist states and ensure receipt does not imply lawyer acceptance.

#### Manual checking gate

- [ ] P04-M01 Upload a fictional document into the approved test folder and open it from CRM and Asana.
- [ ] P04-M02 Ask each AI client what was received and what is missing.
- [ ] P04-M03 Show one unreadable/ambiguous attachment entering review instead of a wrong matter.
- [ ] P04-M04 Verify no unrelated client document is silently associated with the test contact.

#### Release acceptance

- [ ] P04-R01 Record automated and manual evidence in `docs/releases/P04.md`.
- [ ] P04-R02 Reviewer records acceptance or an explicit failed/blocked decision; do not infer approval.
- [ ] P04-R03 Update supported UI/Claude/GPT capabilities, known limitations and operating runbook.
- [ ] P04-R04 Confirm earlier accepted journeys remain usable before expanding scope.

### P05 Follow-ups and communication drafts

**Business promise:** Staff can progress waiting enquiries with approved drafts and accountable next actions.

**PRD coverage:** M07 M05  
**Prerequisites:** P04

#### Implementation tasks

- [ ] P05-T01 Confirm service-specific follow-up rules, approved templates and closure authority.
- [ ] P05-T02 Implement next-follow-up date, due queue, rescheduling reason and ownership.
- [ ] P05-T03 Generate editable drafts from confirmed facts and current templates.
- [ ] P05-T04 Create Outlook drafts where authorised and preserve channel/message reference.
- [ ] P05-T05 Record contact attempt, response/outcome and subsequent next action.
- [ ] P05-T06 Implement hosted basic overdue checks and deduplicated exception records.
- [ ] P05-T07 Expose due-list, draft, record-outcome and reschedule AI tools.

#### Automated checking gate

- [ ] P05-A01 Test due selection across timezones, business-hour rules and reschedules.
- [ ] P05-A02 Ensure drafts distinguish missing facts and do not invent fees/advice.
- [ ] P05-A03 Repeat scheduled checks and confirm one active exception per condition.
- [ ] P05-A04 Verify nonresponse cannot trigger unauthorised closure or sending.
- [ ] P05-A05 Test opt-out/preferences and no-send defaults on controlled tests.

#### Manual checking gate

- [ ] P05-M01 Ask Claude/GPT for due enquiries and prepare selected follow-up drafts.
- [ ] P05-M02 Review drafts as staff and record an actual fictional outcome and next action.
- [ ] P05-M03 Close the interactive client and demonstrate the hosted overdue check still runs.
- [ ] P05-M04 Confirm no real recipient is contacted during the demonstration.

#### Release acceptance

- [ ] P05-R01 Record automated and manual evidence in `docs/releases/P05.md`.
- [ ] P05-R02 Reviewer records acceptance or an explicit failed/blocked decision; do not infer approval.
- [ ] P05-R03 Update supported UI/Claude/GPT capabilities, known limitations and operating runbook.
- [ ] P05-R04 Confirm earlier accepted journeys remain usable before expanding scope.

### P06 Meetings and outcomes

**Business promise:** A meeting request becomes a correctly confirmed booking and recorded follow-up.

**PRD coverage:** M08  
**Prerequisites:** P05

#### Implementation tasks

- [ ] P06-T01 Confirm approved consultation rules, calendar access, lawyers and recipient resolution.
- [ ] P06-T02 Implement request/proposal/confirmation states with timezone and duration.
- [ ] P06-T03 Retrieve permitted availability and present verified slot proposals.
- [ ] P06-T04 Implement authorised booking/invitation, cancellation and rescheduling with calendar references.
- [ ] P06-T05 Link applicable payment requirement and verification state without historic fee assumptions.
- [ ] P06-T06 Capture factual outcome, approved advice reference, document needs and next task.
- [ ] P06-T07 Expose meeting/availability/proposal/authorised booking/outcome AI tools.

#### Automated checking gate

- [ ] P06-A01 Test timezone conversion, daylight-saving boundaries, duration and conflicting bookings.
- [ ] P06-A02 Verify stale slot recheck, repeated booking idempotency and timeout reconciliation.
- [ ] P06-A03 Test recipient ambiguity and permission/approval requirements before invitation.
- [ ] P06-A04 Ensure a proposed slot cannot appear confirmed without calendar evidence.
- [ ] P06-A05 Test outcome persistence and linked next action.

#### Manual checking gate

- [ ] P06-M01 Use an approved test calendar and controlled recipients to demonstrate booking/rescheduling.
- [ ] P06-M02 Ask both AI clients for confirmed meeting details and source event.
- [ ] P06-M03 Record a fictional outcome and open the resulting work.
- [ ] P06-M04 Process owner validates proposed/confirmed and free/paid distinctions.

#### Release acceptance

- [ ] P06-R01 Record automated and manual evidence in `docs/releases/P06.md`.
- [ ] P06-R02 Reviewer records acceptance or an explicit failed/blocked decision; do not infer approval.
- [ ] P06-R03 Update supported UI/Claude/GPT capabilities, known limitations and operating runbook.
- [ ] P06-R04 Confirm earlier accepted journeys remain usable before expanding scope.

### P07 Services proposals and agreements

**Business promise:** Commercial scope and agreement progress are versioned and reviewed.

**PRD coverage:** M09  
**Prerequisites:** P06

#### Implementation tasks

- [ ] P07-T01 Implement approved service catalogue versions, required inputs and authority references.
- [ ] P07-T02 Implement fee/scope proposal versions and designated approver.
- [ ] P07-T03 Prepare agreement request/document from current controlled source.
- [ ] P07-T04 Implement draft/review/approved/signed status with signature evidence links.
- [ ] P07-T05 Track agreement follow-up ownership and material amendment requests.
- [ ] P07-T06 Expose service retrieval, proposal preparation, agreement-status and approval-request AI tools.

#### Automated checking gate

- [ ] P07-A01 Verify unsigned/proposed documents cannot become signed/approved through unrelated task completion.
- [ ] P07-A02 Test role authority, exact-version approvals, expiry and changed-input invalidation.
- [ ] P07-A03 Test currency/entity validation, missing templates and stale authority references.
- [ ] P07-A04 Ensure signed records preserve history and edits create controlled versions.

#### Manual checking gate

- [ ] P07-M01 Prepare a fictional proposal through an AI client and review its scope/version/source.
- [ ] P07-M02 Demonstrate authorised review and signature evidence recording in the UI.
- [ ] P07-M03 Change a material term and show renewed review is required.
- [ ] P07-M04 Process owner accepts catalogue/template authority before real use.

#### Release acceptance

- [ ] P07-R01 Record automated and manual evidence in `docs/releases/P07.md`.
- [ ] P07-R02 Reviewer records acceptance or an explicit failed/blocked decision; do not infer approval.
- [ ] P07-R03 Update supported UI/Claude/GPT capabilities, known limitations and operating runbook.
- [ ] P07-R04 Confirm earlier accepted journeys remain usable before expanding scope.

### P08 Payment verification

**Business promise:** Payment claims and reviewed receipts have separate states and evidence.

**PRD coverage:** M10  
**Prerequisites:** P07

#### Implementation tasks

- [ ] P08-T01 Implement claims, expected payments, verification queue and verified receipt references.
- [ ] P08-T02 Implement reviewed allocations, unmatched receipts and correction history.
- [ ] P08-T03 Calculate outstanding amounts from approved commitments and verified allocations only.
- [ ] P08-T04 Separate currencies/entities and define financial-view access.
- [ ] P08-T05 Route invoice/refund requests to authorised reviewers without bank execution.
- [ ] P08-T06 Expose payment queries, claim/verification requests and reviewer tools.

#### Automated checking gate

- [ ] P08-A01 Verify text claims/screenshots cannot automatically verify payment.
- [ ] P08-A02 Test repeated receipts, allocations, reversals/corrections and numerical/currency accuracy.
- [ ] P08-A03 Reject cross-entity financial access and approval-role bypass.
- [ ] P08-A04 Test incomplete/stale accounting coverage and ensure unknown is not displayed as zero.

#### Manual checking gate

- [ ] P08-M01 Record a fictional claim, verify as authorised accounts reviewer and inspect evidence/audit.
- [ ] P08-M02 Ask Claude and ChatGPT for claimed versus verified payments.
- [ ] P08-M03 Show an unmatched receipt and restricted financial view.
- [ ] P08-M04 Accounts owner accepts reconciliation source and terminology.

#### Release acceptance

- [ ] P08-R01 Record automated and manual evidence in `docs/releases/P08.md`.
- [ ] P08-R02 Reviewer records acceptance or an explicit failed/blocked decision; do not infer approval.
- [ ] P08-R03 Update supported UI/Claude/GPT capabilities, known limitations and operating runbook.
- [ ] P08-R04 Confirm earlier accepted journeys remain usable before expanding scope.

### P09 Instruction and matter opening

**Business promise:** Accepted instructions become owned matters with complete links.

**PRD coverage:** M11  
**Prerequisites:** P08

#### Implementation tasks

- [ ] P09-T01 Define service-specific instruction readiness from current approved policy.
- [ ] P09-T02 Implement client relationship and stable matter identity linked to enquiry/contact.
- [ ] P09-T03 Link approved scope/agreement/receipt and responsible lawyer/entity/jurisdiction.
- [ ] P09-T04 Coordinate folder and work creation using recoverable partial states.
- [ ] P09-T05 Prevent repeated opening while allowing multiple legitimate matters per client.
- [ ] P09-T06 Expose readiness inspection, authorised opening and connected timeline tools.

#### Automated checking gate

- [ ] P09-A01 Test each approved service readiness rule and missing/expired evidence.
- [ ] P09-A02 Repeat matter-open command across restart/timeouts and assert one intended matter.
- [ ] P09-A03 Test partial SharePoint/Asana failure and recovery without losing links.
- [ ] P09-A04 Verify payment or task completion alone cannot bypass instruction authority.

#### Manual checking gate

- [ ] P09-M01 Open a fictional eligible matter through Claude and inspect it in GPT/UI.
- [ ] P09-M02 Trace enquiry, agreement, receipts, documents and work from the matter.
- [ ] P09-M03 Show an ineligible request blocked with actionable missing conditions.
- [ ] P09-M04 Legal/intake owners accept numbering, relationships and readiness checks.

#### Release acceptance

- [ ] P09-R01 Record automated and manual evidence in `docs/releases/P09.md`.
- [ ] P09-R02 Reviewer records acceptance or an explicit failed/blocked decision; do not infer approval.
- [ ] P09-R03 Update supported UI/Claude/GPT capabilities, known limitations and operating runbook.
- [ ] P09-R04 Confirm earlier accepted journeys remain usable before expanding scope.

### P10 Legal delivery for one service

**Business promise:** A matter progresses through document readiness, drafting and lawyer review.

**PRD coverage:** M12  
**Prerequisites:** P09

#### Implementation tasks

- [ ] P10-T01 Implement one approved legal-service workflow and expand only after acceptance.
- [ ] P10-T02 Add matter owner/supervisor, stages, readiness and blocker queues.
- [ ] P10-T03 Record confirmed deadlines/hearings with source and explicit timezone.
- [ ] P10-T04 Implement drafting/review version states and supervisor decisions.
- [ ] P10-T05 Add one useful AI document-assistance journey with source provenance and review.
- [ ] P10-T06 Generate approved-status client-update drafts.
- [ ] P10-T07 Implement closure requests, approval/evidence and reopening history.
- [ ] P10-T08 Expose permitted matter/readiness/deadline/draft/review/closure-request tools.

#### Automated checking gate

- [ ] P10-A01 Verify inferred dates remain suggestions and deadline alerts use confirmed evidence.
- [ ] P10-A02 Test document readiness and version-specific review/approval invalidation.
- [ ] P10-A03 Test AI output provenance, unsupported statements and embedded instructions.
- [ ] P10-A04 Ensure draft output/task completion cannot imply filing or legal closure.
- [ ] P10-A05 Run regression for enquiry-to-matter history and permissions.

#### Manual checking gate

- [ ] P10-M01 Walk a fictional matter through the approved service journey with a supervising lawyer.
- [ ] P10-M02 Correct one AI draft and preserve both versions and review evidence.
- [ ] P10-M03 Ask both assistants for blocked matters and confirmed upcoming deadlines.
- [ ] P10-M04 Request closure and demonstrate required authorised evidence/review.

#### Release acceptance

- [ ] P10-R01 Record automated and manual evidence in `docs/releases/P10.md`.
- [ ] P10-R02 Reviewer records acceptance or an explicit failed/blocked decision; do not infer approval.
- [ ] P10-R03 Update supported UI/Claude/GPT capabilities, known limitations and operating runbook.
- [ ] P10-R04 Confirm earlier accepted journeys remain usable before expanding scope.

### P11 Management decision centre

**Business promise:** Management can query and resolve cross-module decisions with evidence.

**PRD coverage:** M13  
**Prerequisites:** P10

#### Implementation tasks

- [ ] P11-T01 Build cross-module priorities, blockers, decisions, ageing and workload views.
- [ ] P11-T02 Implement decision package, authority, exact proposal version and delegation.
- [ ] P11-T03 Track decision execution outcome and related work.
- [ ] P11-T04 Define aggregate metrics and data/source coverage; exclude test records.
- [ ] P11-T05 Add cross-module AI search, briefing, pending decision and authorised decision tools.
- [ ] P11-T06 Add export/report permissions and bounded query behaviour.

#### Automated checking gate

- [ ] P11-A01 Compare aggregate metrics with known fixtures and exclude fictional business conversion counts.
- [ ] P11-A02 Test organisation/role filtering consistently across UI, API, MCP and exports.
- [ ] P11-A03 Test stale decision proposals and approved-action execution policy.
- [ ] P11-A04 Verify answers include sources/as-of state and unknown coverage.

#### Manual checking gate

- [ ] P11-M01 Kashif asks each assistant what needs his decision and opens supporting records.
- [ ] P11-M02 Delegate/approve a controlled fictional request and trace execution result.
- [ ] P11-M03 Show different management/staff views and a missing-source warning.
- [ ] P11-M04 Sponsor reviews usefulness and metric definitions rather than only visual polish.

#### Release acceptance

- [ ] P11-R01 Record automated and manual evidence in `docs/releases/P11.md`.
- [ ] P11-R02 Reviewer records acceptance or an explicit failed/blocked decision; do not infer approval.
- [ ] P11-R03 Update supported UI/Claude/GPT capabilities, known limitations and operating runbook.
- [ ] P11-R04 Confirm earlier accepted journeys remain usable before expanding scope.

### P12 Background oversight and operations

**Business promise:** Exceptions and briefings are recorded while interactive clients are closed.

**PRD coverage:** M14  
**Prerequisites:** P11

#### Implementation tasks

- [ ] P12-T01 Implement versioned monitoring conditions across launched modules.
- [ ] P12-T02 Add monitoring run scope, heartbeat/last-success, failures and incident ownership.
- [ ] P12-T03 Implement acknowledgement/escalation/resolution and deduplicated alert delivery.
- [ ] P12-T04 Add optional AI briefing only after deterministic selection with bounded costs.
- [ ] P12-T05 Expose system health, incident and authorised acknowledgement tools.
- [ ] P12-T06 Define support schedule, incident runbook and application-enforced cost/rate controls.
- [ ] P12-T07 Exercise full backup/restore and integration credential recovery.

#### Automated checking gate

- [ ] P12-A01 Test missed/failed schedules, restart, duplicate runs and exception resolution.
- [ ] P12-A02 Verify scope restrictions and minimum necessary data for background service accounts.
- [ ] P12-A03 Test alert delivery failures and cost/rate limits.
- [ ] P12-A04 Restore a representative environment and compare records/jobs/audit consistency.
- [ ] P12-A05 Prove no interactive browser/desktop process is required.

#### Manual checking gate

- [ ] P12-M01 Close Claude/GPT and demonstrate one monitored exception and persisted incident.
- [ ] P12-M02 Open both clients later and retrieve the incident and coverage timestamps.
- [ ] P12-M03 Perform restore/recovery walkthrough and record observed recovery time/data loss.
- [ ] P12-M04 Maintainer and sponsor accept monitored scope and support limitations.

#### Release acceptance

- [ ] P12-R01 Record automated and manual evidence in `docs/releases/P12.md`.
- [ ] P12-R02 Reviewer records acceptance or an explicit failed/blocked decision; do not infer approval.
- [ ] P12-R03 Update supported UI/Claude/GPT capabilities, known limitations and operating runbook.
- [ ] P12-R04 Confirm earlier accepted journeys remain usable before expanding scope.

### P13 Property operations

**Business promise:** One property repair progresses from request to evidenced completion.

**PRD coverage:** M15  
**Prerequisites:** P12

#### Implementation tasks

- [ ] P13-T01 Add property/tenancy/tenant relationships with correct entity ownership.
- [ ] P13-T02 Implement repair/inspection requests, quotes, approval, supplier and completion evidence.
- [ ] P13-T03 Add reconciled-rent reference and arrears-check follow-up queue.
- [ ] P13-T04 Add sale/government documentation milestones after repair journey acceptance.
- [ ] P13-T05 Integrate work/documents/financial review and management views.
- [ ] P13-T06 Expose authorised property timeline, repair, quote and work coordination tools.

#### Automated checking gate

- [ ] P13-A01 Test tenant/property/entity permissions and supplier/quote association.
- [ ] P13-A02 Verify approval before commitment and changed quote requires renewed review.
- [ ] P13-A03 Test completion evidence, duplicate work and finance-source freshness.
- [ ] P13-A04 Run core client-module regression after adding property roles.

#### Manual checking gate

- [ ] P13-M01 Progress one fictional repair through quote approval, Asana work and evidence.
- [ ] P13-M02 Ask Claude/GPT for outstanding repairs and approvals.
- [ ] P13-M03 Show rent coverage as reconciled/unknown appropriately.
- [ ] P13-M04 Property owner accepts workflow and supplier authority.

#### Release acceptance

- [ ] P13-R01 Record automated and manual evidence in `docs/releases/P13.md`.
- [ ] P13-R02 Reviewer records acceptance or an explicit failed/blocked decision; do not infer approval.
- [ ] P13-R03 Update supported UI/Claude/GPT capabilities, known limitations and operating runbook.
- [ ] P13-R04 Confirm earlier accepted journeys remain usable before expanding scope.

### P14 Expenses and supplier coordination

**Business promise:** Operational financial requests reach accounts with evidence and decision history.

**PRD coverage:** M10 M15  
**Prerequisites:** P13

#### Implementation tasks

- [ ] P14-T01 Add expense/supplier/invoice/refund request categories and authority mappings.
- [ ] P14-T02 Link request evidence, property/matter/entity and reviewed approval.
- [ ] P14-T03 Record accounting reference and resolution; preserve ledger as external authority.
- [ ] P14-T04 Build missing-evidence and outstanding-approval queues.
- [ ] P14-T05 Expose authorised requests, status and decision tools.

#### Automated checking gate

- [ ] P14-A01 Test entity/currency boundaries and authority per category.
- [ ] P14-A02 Reject payment execution or bank-account mutation through coordination tools.
- [ ] P14-A03 Test changed proposal and duplicate invoice/request detection.
- [ ] P14-A04 Verify reporting reconciles with source references and not a shadow ledger.

#### Manual checking gate

- [ ] P14-M01 Prepare a fictional supplier request, review evidence and track approved resolution.
- [ ] P14-M02 Query missing evidence through both assistants.
- [ ] P14-M03 Accounts owner validates terminology, authority and source mapping.

#### Release acceptance

- [ ] P14-R01 Record automated and manual evidence in `docs/releases/P14.md`.
- [ ] P14-R02 Reviewer records acceptance or an explicit failed/blocked decision; do not infer approval.
- [ ] P14-R03 Update supported UI/Claude/GPT capabilities, known limitations and operating runbook.
- [ ] P14-R04 Confirm earlier accepted journeys remain usable before expanding scope.

### P15 Recruitment and staff operations

**Business promise:** Restricted candidate/onboarding journeys become accountable work.

**PRD coverage:** M16  
**Prerequisites:** P14

#### Implementation tasks

- [ ] P15-T01 Add restricted candidate intake, application completeness, evidence and assessment states.
- [ ] P15-T02 Implement interview coordination and human-reviewed shortlist/offer decisions.
- [ ] P15-T03 Implement joining/onboarding account/access/training and assigned-work checklists.
- [ ] P15-T04 Add attendance exceptions and payroll-preparation evidence with restricted reviewers.
- [ ] P15-T05 Add editable daily/weekly reports linked to actual tasks and evidence.
- [ ] P15-T06 Implement offboarding, asset/access checks and session/tool access revocation.
- [ ] P15-T07 Expose scoped HR/onboarding/reporting tools.

#### Automated checking gate

- [ ] P15-A01 Test HR/salary/category restrictions across every surface and export.
- [ ] P15-A02 Verify AI recommendations cannot decide employment or payroll approvals.
- [ ] P15-A03 Test onboarding repeated execution and offboarding immediate access denial.
- [ ] P15-A04 Verify reports distinguish actual work, research, blockers and proposals.

#### Manual checking gate

- [ ] P15-M01 Run one fictional candidate/onboarding journey and query it through authorised assistants.
- [ ] P15-M02 Show an unrelated staff user cannot access salary/candidate evidence.
- [ ] P15-M03 Produce a reviewable daily report and demonstrate offboarding denial.
- [ ] P15-M04 HR owner accepts actual authority and assessment criteria.

#### Release acceptance

- [ ] P15-R01 Record automated and manual evidence in `docs/releases/P15.md`.
- [ ] P15-R02 Reviewer records acceptance or an explicit failed/blocked decision; do not infer approval.
- [ ] P15-R03 Update supported UI/Claude/GPT capabilities, known limitations and operating runbook.
- [ ] P15-R04 Confirm earlier accepted journeys remain usable before expanding scope.

### P16 Client and partner participation

**Business promise:** External users submit and receive only approved information.

**PRD coverage:** M17  
**Prerequisites:** P15

#### Implementation tasks

- [ ] P16-T01 Add partner relationships, approved agreement links and referral attribution.
- [ ] P16-T02 Implement duplicate-reviewed referral intake connected to enquiries.
- [ ] P16-T03 Implement limited portal identity and document submission/request views.
- [ ] P16-T04 Expose approved status and communication preferences; internal notes remain private.
- [ ] P16-T05 Add feedback and referral/service metrics with known provenance.
- [ ] P16-T06 Add explicitly limited external tool policies and internal referral query tools.

#### Automated checking gate

- [ ] P16-A01 Test cross-client/partner access, object-ID guessing and internal-field leakage.
- [ ] P16-A02 Test file submission/duplicate handling and ownership mapping.
- [ ] P16-A03 Verify attribution and conversion metrics exclude unsupported/mocked data.
- [ ] P16-A04 Test revocation, expiring links and external export restrictions.

#### Manual checking gate

- [ ] P16-M01 Use two fictional clients and partners to demonstrate isolation.
- [ ] P16-M02 Submit evidence and referral, then inspect the connected internal journey.
- [ ] P16-M03 Ask internal Claude/GPT for referral progress without exposing restricted external access.
- [ ] P16-M04 Process owner approves every externally visible status/data field.

#### Release acceptance

- [ ] P16-R01 Record automated and manual evidence in `docs/releases/P16.md`.
- [ ] P16-R02 Reviewer records acceptance or an explicit failed/blocked decision; do not infer approval.
- [ ] P16-R03 Update supported UI/Claude/GPT capabilities, known limitations and operating runbook.
- [ ] P16-R04 Confirm earlier accepted journeys remain usable before expanding scope.

### P17 Migration scale and operational hardening

**Business promise:** Expand active data and workload without losing integrity or control.

**PRD coverage:** All modules  
**Prerequisites:** Incremental from P02; final gate after selected portfolio releases

#### Implementation tasks

- [ ] P17-T01 Inventory approved active legacy records and define dry-run migration/cutover/rollback.
- [ ] P17-T02 Map existing references, duplicate identities and incomplete histories with review.
- [ ] P17-T03 Validate import reconciliation, source coverage, numbering and preserved evidence links.
- [ ] P17-T04 Load-test representative query/event/AI workloads and identify actual bottlenecks.
- [ ] P17-T05 Separate/scalably host workers or services only where measurements justify it.
- [ ] P17-T06 Define recovery objectives, alerts, retention, archival and operating cost reporting.
- [ ] P17-T07 Review all live module AI capabilities, role maps and integration contracts.
- [ ] P17-T08 Document production rollout, training, manual fallback and ongoing maintenance.

#### Automated checking gate

- [ ] P17-A01 Test import dry run, rerun, conflict review and rollback without duplicate records.
- [ ] P17-A02 Compare imported counts/references/financial sources with approved input.
- [ ] P17-A03 Run selected full journey/permission regressions and schema upgrade checks.
- [ ] P17-A04 Run load, backup/restore and incident recovery checks against defined objectives.
- [ ] P17-A05 Scan for secrets and sensitive trace retention; validate operating cost caps.

#### Manual checking gate

- [ ] P17-M01 Business owners accept migrated sample records and known history gaps.
- [ ] P17-M02 Demonstrate role-appropriate full journeys in Claude, GPT and web UI.
- [ ] P17-M03 Review measured performance, recovery evidence and budget before expansion.
- [ ] P17-M04 Record explicit production release authorisation and handover acceptance.

#### Release acceptance

- [ ] P17-R01 Record automated and manual evidence in `docs/releases/P17.md`.
- [ ] P17-R02 Reviewer records acceptance or an explicit failed/blocked decision; do not infer approval.
- [ ] P17-R03 Update supported UI/Claude/GPT capabilities, known limitations and operating runbook.
- [ ] P17-R04 Confirm earlier accepted journeys remain usable before expanding scope.

## Gate evidence template

Copy this into the relevant release record and complete factual results.

```markdown
# Pxx release evidence
Scope and PRD coverage:
Build or commit:
Environment and fictional fixture identifiers:
Implemented tasks:
Automated commands and results:
Claude actual read and write result:
ChatGPT actual read and write result:
UI result and parity:
External provider smoke-test result where applicable:
Permission and retry evidence:
Manual reviewer and decision:
Blocked or failed checks:
Known limitations and coverage:
Recovery or fallback instructions:
Authorised deployment scope:
Next smallest increment:
```

## Blocker management

Record blocker ID, affected task/gate, reason, owner, requested decision/access and independent work still possible. Do not expose credentials. Keep a live check blocked until its real dependency is satisfied. A blocked channel does not prevent work on the shared CRM, but it does prevent declaring the channel milestone accepted.

If a planned increment is too large for one developer, split its implementation and demonstrate the working subset. Label it as a partial increment, retain its unresolved gates, and preserve both AI interfaces for the subset that is shown.

## Maintenance after each accepted release

- [ ] Review failed jobs/integration drift and model-action corrections.
- [ ] Review token refresh, webhook subscriptions, rate limits and pending reconciliation.
- [ ] Apply relevant dependency updates with regression evidence.
- [ ] Check backups and exercise restore according to the agreed policy.
- [ ] Review staff role changes and revoked access.
- [ ] Measure adoption, source coverage, costs and support effort.
- [ ] Refine the backlog using actual user feedback and accepted business authority.

Feature enhancement is separate from routine maintenance. An operational module remains supported while the next one is built.
