# Firm authorization status

The current code is an intermediate step toward the tenant boundary in [PRD.md](../../PRD.md). A firm-membership migration and context endpoint exist. The selected membership can determine a role and revoked membership is checked on request. This does not yet make the CRM multi-tenant.

## Firm settings API

The selected-firm settings endpoint supports a display name, country, locale, time zone and currency. Its lookup checks the authenticated membership. Writes require the membership role to carry the explicit firm:settings:write capability and the version from the last read. Every successful write records the firm, actor, and before and after settings in a dedicated audit table. Suspended firms are hidden from firm discovery and return the same 404 as an inaccessible firm.

The capability is opt-in. Existing roles receive no automatic grant. The disposable demo continues using its existing routes. Customer onboarding and a settings UI are separate acceptance gates.

The additive migration supplies UTC, en, and version 1 for existing firms. Take a database backup before a hosted rollout and deploy the migration before the API. For application rollback, redeploy the prior application and retain the additive schema so audit history survives.

## Remaining boundaries

- Contacts, enquiries, metrics, attachments and audit in the CRM routes/services still use inherited shared access patterns. Every row and query needs firm ownership.
- Provider account selection, incoming events and worker claims still rely on deployment-level configuration. No second firm should connect a real provider yet.
- Approved knowledge, vectors, assistant tools and MCP need firm and document entitlement checks.
- A Neon Auth self-service account currently opens a disposable fictional SQLite workspace in staging. It is not a persistent customer account. Existing Supabase staff authentication and OAuth paths remain in code and must be reconciled before production. The inherited scripted assistant endpoint is disabled because its responses used fixed demo scenarios.
- The initial firm migration is one step. Schema backfill, constraints, RLS, migration rollback and two-firm isolation need acceptance evidence.

## Verification required

Use two firms with overlapping contact identifiers. Test reads, mutations, list/filter, file access, vector search, queues, webhooks, provider connections, audit, exports, user removal and workspace switching. An unknown firm and a firm outside membership must not disclose records or firm existence. The public demo and any external sending remain isolated or disabled until these tests pass.

## Local verification, 30 November 2026

The API regression test covers different roles for the same staff member across two firms, outsider denial, invalid input, stale writes, audit, and suspension. The migration chain passed on embedded PostgreSQL with a pre-existing fictional organization, and the audit table denied direct access to browser database roles. The API suite moved from 203 to 204 passing tests. The same two Asana intake tests and one WhatsApp filing test failed on both runs.

## Persistent workspace preview

The preview exposes /workspaces for verified Neon users to register one initial firm or select an accessible firm. The onboarding transaction creates the firm, owner membership, a versioned fictional-use acknowledgement and an audit event. Retries return the existing firm. The account receives no legacy API permissions, and firm mode blocks inherited API and MCP routes and background workers.

The first tenant CRM workflow supports adding and searching contacts, creating enquiries against a same-firm contact, and updating stage and next action. It uses new tenant-owned records, transaction-local PostgreSQL row security, a composite contact reference, and firm-scoped request keys. Existing demo or inherited client records are not migrated into these tables.

For an isolated preview, apply the migrations and set FIRM_WORKSPACES_ENABLED=true on both the API and Next.js. Configure NEON_WORKSPACE_AUTH_URL on the API to match the dedicated preview auth branch used by the frontend. Keep the flag off on the existing hosted deployment while privilege, invitation, provider and customer acceptance work continues. To roll back the application, disable the flag and keep the additive tables so preview and audit records survive.

Firm owners can issue two-day invitation links for intake staff and viewers. A link is shown once and must be shared by the owner. Acceptance requires a verified Neon account with the invited email. Intake staff can manage contacts and enquiries. Viewers can read them. Owners can revoke outstanding links or remove a member, which also revokes outstanding links for the accepted email. The audit log records issuance, acceptance and revocation without storing the invitation token.

Staff can convert a qualified enquiry into a matter after choosing an active same-firm assignee and entering a firm-unique reference. The original enquiry remains linked. The matter starts in pending review and staff can mark it open, then closed. These statuses track work and carry no conflict clearance or engagement decision. Evidence references are plain text until document access is implemented.

## Website intake preview

An owner enables Website intake, enters the consent text, and copies the server token. Store the token in the website backend. The website backend sends POST /api/workspaces/{firm_id}/website-intake/submissions to the Render API with X-Intake-Token and a JSON body containing submission_id, full_name, email, original_request, source_url, consent_version, and consent set to true after the visitor opts in. Leave website empty as a bot trap. Use a stable submission ID for retries. Update the website consent and token together when rotating. The endpoint accepts up to 100 new records each UTC day per firm in the preview.

An accepted submission creates a contact and an enquiry in one transaction. Staff see a new-website-submissions alert and can inspect the provenance and accepted consent from the enquiry. The saved source leaves out URL credentials, query text, and fragments. Each submission receives its own contact for review.

The firm overview counts new enquiries, new website enquiries, matters awaiting review, and open matters from saved records. It displays when the counts were generated and can refresh them on demand.

## Firm knowledge preview

Firm owners draft policies, service descriptions, and response templates with a source reference. Approval records the reviewer, effective date, and review due date. Members see the current approved version. Owners also see drafts and superseded versions. When a revision is approved it replaces its predecessor in the member view in the same transaction. The workspace marks approved entries whose review date has passed.

## Document originals preview

Firm staff can register fictional UTF-8 text files up to 256 KiB and optionally link them to an existing contact, enquiry, or matter in the same firm. Originals are stored with their SHA-256 hash and uploader; downloads return the exact bytes as attachments. Owners can restrict a file to owners. List and download requests both enforce that restriction. The API checks document access independently of the browser controls.

## Enquiry queues

Firm owners and intake staff can assign enquiries to active firm owners or intake staff and set deadlines. The queue offers Assigned to me, Unassigned, and Overdue filters for open work. The firm overview counts all open work, including enquiries beyond the first results page. Removing a staff membership unassigns their open enquiries and advances their versions so stale edits are rejected.

## Staff notifications

Website intake can route new enquiries and their alerts to an active default assignee. With no eligible assignee, enquiries enter the unassigned queue and alerts are visible to intake staff and owners. Reassigning an open enquiry alerts its new assignee. Staff can open the enquiry directly from an alert and mark the alert as read independently. Alerts are stored with the enquiry update and are shown in the workspace inbox.

## Follow-up review

Staff can submit an immutable follow-up draft for an open enquiry. Owners can review any firm draft; intake staff see drafts they authored. The review records the owner and exact decision. Approval requires the enquiry version to match, the author to retain access, and the two-day review window to remain open. Approved drafts are review records and do not send messages.

Knowledge search matches titles, source references and body text within the active firm. Search returns current approved entries with their source, version, effective date and review status. Owners can clear the search to return to their editorial list of drafts and prior versions.

## Follow-up assistant preview

The owner can enable suggestions for the firm. Staff select an open enquiry and search current approved guidance. The model receives the fictional enquiry text and up to three matching sources, with client and source text treated as data. Staff see the guidance supplied to the model, can edit the suggestion, and explicitly submit it through the existing approval workflow. The preview allows up to 20 generation attempts per UTC day per firm and records request and outcome metadata. Model access stays disabled by default for each firm and requires the existing AI_MODEL_API_URL, AI_MODEL_API_KEY and AI_MODEL_NAME backend configuration.
