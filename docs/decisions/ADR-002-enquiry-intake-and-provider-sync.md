# ADR-002: One enquiry record and explicit provider sync

Status: proposed for the synthetic intake pilot (2026-10-14). This does not authorise historical migration or live client messaging.

## Decision

SAK OS owns the contact, enquiry ID, intake stage, accountable owner, next action, due date, qualification outcome, meeting outcome and management decision. An Asana form submission creates a task in the approved intake project; that task is an input to SAK OS and retains its original history. Asana owns work-task assignment, comments and completion, subject to an explicit map of which status changes may be reflected in SAK OS. SharePoint owns document content and versions; SAK OS stores only document metadata, hashes, review state and stable SharePoint identifiers/links. No provider is an unrestricted bidirectional mirror.

The pilot source is Asana project `1219479760596050`. The synthetic evidence destination is the new `SAK OS Intake Pilot - Synthetic` folder under `Masterdraft / Shared Documents / 037-HR and Staff - Restricted / 01 Current Staff / Legacy Staff Working Files / 003-Mahad`. Its drive ID is `b!bvlrGjRNhk2hXGlNeG9Ph7GugEcQ229MryjBc3zBZPQEVsLI9TURQ5-mOCuTXVqj` and folder item ID is `017U75YM3UEG7F2Z637RAZMAF2BAWRYCLA`. This HR folder is for synthetic testing only; a production client-evidence library and permissions must be selected separately.

Provider API operations are routed through Composio using a project-scoped key and explicit Asana and SharePoint connected-account IDs. SAK OS does not store their OAuth tokens or a Microsoft client secret. Future email, calendar and messaging adapters should use the same Composio boundary with their own scoped accounts and field authority. The shared Composio Connect MCP URL is for an interactive agent; it is not the Railway worker's credential.

## Intake path

1. A submission to the approved Asana form creates a task in the pilot project. Record the task GID as the immutable source ID. Do not import all historical tasks on webhook registration.
2. A Composio Asana trigger should alert SAK OS to the change. Verify Composio's signed webhook, persist the event, acknowledge quickly, then fetch the current task and its form/custom-field values through Composio. Reconcile periodically because triggers can miss events. The existing direct Asana webhook is legacy pilot code and must not be enabled for a Composio-only rollout. Do not infer a form submission merely from a task name or section; only import tasks satisfying a verified form-origin rule.
3. Normalize the source payload, retain its original content and source link, match a contact conservatively, and create one enquiry or queue an ambiguous match for review. Unique constraints on `(provider, source_type, source_id)` and the CRM idempotency key prevent duplicate enquiries during retries.
4. Assign the configured intake owner, an initial next action and a due date under an approved service-level policy. Proposed response times in the review are not active rules until adopted. Urgent deadline flags enter an exception queue; they do not imply legal advice or eligibility.
5. Reflect the SAK OS enquiry ID and link into the Asana task, then record the provider task GID and the sync result. A failed write stays visible and retryable. Updates from Asana are accepted only for explicitly Asana-owned fields.
6. Create a folder for that **synthetic** enquiry beneath the pilot SharePoint folder using the internal enquiry ID, and store the resulting `driveId`/`itemId` in SAK OS. File an attachment only after the enquiry association is certain; preserve file version/hash and mark the document *received*, not reviewed or approved. Propagate a permission-checked link to the CRM and Asana task.

## Pipeline mapping

The proposed operational stages are `new`, `contact_in_progress`, `qualification_pending`, `qualified_ready_for_meeting`, `meeting_booked`, `meeting_completed`, `decision_engagement`, and `closed`. `converted` is an outcome/disposition, not the same as an ordinary closed enquiry. Closure requires a reason. Qualification means ready for consultation, not a legal opinion. Each transition must record actor, timestamp, source and evidence; management-only decisions remain management-only. Existing SAK OS stage values (`new`, `identity_review`, `awaiting_info`, `assessment`, `meeting_requested`) need a migration plan before changing production records. Existing Asana sections are not assumed to have one-to-one meanings.

## Delivery semantics

“Real time” here means webhook-driven, normally prompt **eventual consistency**, with visible pending/failed states and reconciliation. A single atomic update across PostgreSQL, Asana and SharePoint is impossible. The SAK OS database transaction owns the enquiry and outbound work request. One worker owns each outbound retry; it checks for an existing provider object before creating another. Provider changes have explicit field authority and conflict handling. The management dashboard reads deduplicated CRM enquiry and event records, never raw Asana task counts.

## Pilot gates

- The personal Composio connections can read the Asana test project and the SharePoint pilot folder. Verify that the backend Composio project has its own active accounts and passes the read-only connection check; the personal connection does not supply Railway credentials. Confirm the exact form schema, form-origin marker, task permissions and Composio trigger/webhook signature before enabling sync.
- Confirm the CRM staff ID for Hazika, meeting referral mapping for SK, stage transitions, response-time standards and who approves each external communication. Never infer those mappings from names alone.
- Run synthetic create, duplicate webhook, out-of-order update, Asana outage/retry, ambiguous contact, SharePoint upload failure and wrong-folder tests. Check that one enquiry and one task/folder remain linked, with no lost original record.
- Only after the synthetic gate passes, choose a production client-evidence SharePoint library and approve live data processing. Do not use the Mahad HR folder for real client evidence.

## Sources

- Asana webhooks: https://developers.asana.com/docs/webhooks-guide
- Asana form submissions create project tasks: https://help.asana.com/s/article/forms
- Microsoft Graph selected permissions: https://learn.microsoft.com/en-us/graph/permissions-selected-overview
- Microsoft Graph drive item delta: https://learn.microsoft.com/en-us/graph/api/driveitem-delta
- Existing product tasks: `TASKS.md` P02-P04
