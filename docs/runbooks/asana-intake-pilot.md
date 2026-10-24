# Synthetic Asana intake pilot

The code accepts one approved Asana form source in project `1219479760596050`,
creates a synthetic CRM enquiry, assigns the configured owner, and writes the CRM
reference back to that verified test task. SharePoint synchronization is separately
disabled by default; no folder or attachment job is scheduled while
`SHAREPOINT_SYNC_ENABLED=false`. Each provider operation has a durable retry or
review state. A configurable project scan recovers eligible tasks missed by
webhooks. No production client documents belong in the pilot destination.

## Configuration gate

Set `PROVIDER_SYNC_ENABLED=false` until all values below are verified on the Railway
API service. Provider operations use Composio connected accounts rather than
provider tokens in SAK OS. Keep the Composio project key and webhook route token
in Railway secrets, never in Git, Vercel public variables or Asana task fields.

The shared `https://connect.composio.dev/mcp` URL is for an interactive MCP
client. This backend uses a project-scoped Composio API key and explicit account
IDs for deterministic worker jobs. A connection made in a personal ChatGPT
session is not automatically available to the Railway project. Configure
`COMPOSIO_API_KEY`, `COMPOSIO_ASANA_ACCOUNT_ID` and
`COMPOSIO_SHAREPOINT_ACCOUNT_ID` from the same Composio project. The key must
have permission to execute the selected tools. The code pins Asana toolkit
version `20261008_00` and SharePoint version `20261009_00`; review schemas
before updating these versions. The backend reads each active connected
account's user ID and passes it as `entity_id` when executing tools; no extra
user-ID variable is needed.

1. Connect the Mahad Asana identity to the backend Composio project and verify
   access to Asana project `1219479760596050`. The test project has no native
   custom fields. For its published intake form, set `ASANA_FORM_ORIGIN_SIGNATURE`
   to the exact intake form URL and map description answers with `$notes:<question
   label>` sources; `$task.name` is available for the Name answer. The backend
   requires the form footer, a `TEST-` task title, no `created_by` user, and test
   project membership. Qualification-form submissions are not new leads.
   Set `ASANA_QUALIFICATION_FORM_SIGNATURE` to the exact published
   qualification form URL. A synthetic qualification submission must contain
   the canonical task URL for an already imported lead in the same test
   project. The backend links it as a review item on that lead without
   changing the lead stage or making a qualification decision. It appends the
   same CRM reference to the verified qualification task for staff to follow.
   Map at least
   `contact_name`, `original_request`, and a phone or email in
   `ASANA_FORM_FIELD_MAP`. A field source can be a custom-field GID or
   `$task.name` / `$notes:<question label>`. The real test form also needs
   `safe_contact_method`, `contact_value`, and `contact_permission` mapped.
2. For a different form with a native origin custom field, use
   `ASANA_FORM_ORIGIN_FIELD_GID` and `ASANA_FORM_ORIGIN_VALUE` instead. A normal
   task without the selected origin evidence enters review. Set
   `ASANA_INTAKE_START_AT` to a precise
   timezone-aware cutover. Older tasks are never imported by reconciliation.
3. The approved synthetic-pilot owner is the active Mahad CRM account and the
   first-contact target is 10 **calendar** minutes. Set
   `ASANA_INTAKE_OWNER_ID` to that account's ID and
   `INTAKE_FIRST_CONTACT_MINUTES=10` for this pilot only.
4. Keep `SHAREPOINT_SYNC_ENABLED=false` while SharePoint writes are disallowed.
   If a later synthetic SharePoint pilot is approved, connect SharePoint to the
   same backend Composio project. Set
   `SHAREPOINT_SITE_NAME`, `SHAREPOINT_PILOT_PARENT_PATH`, and the pilot
   drive/folder IDs. The connected Microsoft identity must have only the
   approved pilot access. Before any write, run the read-only check
   `python -m scripts.check_composio_connections` with the Railway
   configuration. It checks the project and folder but creates nothing.
5. Fetch the Asana trigger catalog in the backend Composio project, select a
   task-created trigger for the test project, and inspect its payload for a
   `task_gid` or `task.gid` field. Configure a signed webhook subscription
   to `https://<api-host>/api/integrations/composio/webhook`. Set
   `COMPOSIO_WEBHOOK_SECRET` and `COMPOSIO_ASANA_TRIGGER_SLUG` from that
   subscription and trigger. The endpoint verifies signature, timestamp,
   account ID, trigger slug and task GID before enqueuing. When the Composio
   secret is configured, the legacy direct Asana endpoint returns 410.
   Set `ASANA_RECONCILIATION_SECONDS=60` for the synthetic pilot. A one-minute
   Composio project scan recovers form submissions missed by the trigger while
   keeping the approved 10-minute contact target feasible. The due time is
   calculated from Asana's task creation time, even when import is delayed.
   Composio may forward unrelated workspace events despite the trigger's
   project configuration. The signed receiver acknowledges those events but
   never fetches or imports their tasks; only this test project's GID passes.

Set `PROVIDER_SYNC_ENABLED=true` only for the synthetic pilot after the schema
migration and configuration are in place. With no native CRM reference field,
the CRM ID is appended to the verified test task's notes. Existing tasks are
not bulk imported; only tasks created after the cutover with verified form
evidence qualify. Do not enable SharePoint sync under the current no-write
instruction.

## Acceptance and recovery

Submit a synthetic intake form response with a unique email, then submit the
same webhook twice. Expect one CRM enquiry, one Asana task link, and a CRM
reference appended to the verified test task. With SharePoint sync disabled,
expect no SharePoint job, folder or upload. If a later SharePoint pilot is
approved, the folder name is the CRM display ID and a native Asana attachment
is copied with an `asana-<attachment-gid>-` prefix; confirm its SHA-256 and
source GID in `enquiry_documents`. The CRM screen shows provider links and
pending work.
Submit a synthetic qualification response with the imported lead's canonical
test-project task URL. Expect a linked review item and no automatic stage,
booking, quote or management decision. A second review for the same lead or a
URL to another project requires staff review.

Management can inspect `GET /api/integrations/queue`, retry a reviewed item
with `POST /api/integrations/retry/{event|job}/{id}`, and run one worker step
with `POST /api/integrations/process-once`. Investigate the reason before a
retry. An ambiguous contact, unexpected form source, external attachment,
missing permission or SharePoint name conflict must be reviewed rather than
silently associated. Never delete original Asana records to repair a mismatch.

`GET /api/metrics/intake` counts live CRM enquiries; `?is_test=true` counts
synthetic pilot records separately. Rates have no value when their denominator
is zero. Asana task totals are not used for management conversion metrics.

To stop the pilot, set `PROVIDER_SYNC_ENABLED=false` and redeploy the API.
Keep source tasks, CRM records, jobs and SharePoint files for reconciliation.

## P02: Send a CRM next action to Asana

Outbound work is limited in code to test project `1219479760596050` and open
synthetic enquiries. Configure `ASANA_WORK_ENABLED=true` and
`ASANA_WORK_ASSIGNEE_MAP` as a JSON object from CRM user IDs to Asana user
GIDs. The initial approved mapping is Mahad's CRM account
`usr-d727a810-d04b-470d-98cd-ef4afa3acc2a` to his connected Asana user
`1219099026283796`. Leave unmapped staff blocked until their identity is
verified. Keep `SHAREPOINT_SYNC_ENABLED=false`.

With `ASANA_WORK_AUTO_ENABLED=true`, SAK OS scans every 15 seconds and queues
one work task automatically when a synthetic CRM-originated enquiry is open,
has an active mapped owner, a next action and a due time. Existing eligible
records are picked up after rollout. Records imported from an Asana form retain
their source task and are not given a duplicate work task. Staff can use
**Queue now** to request immediate delivery. Claude and ChatGPT can use
`sak_request_asana_work`, `sak_get_asana_work` and `sak_retry_asana_work` with
the same CRM permissions. The request requires the enquiry's current version
so an old screen or AI read cannot queue stale work. Each enquiry has one durable work request and at
most one linked Asana work task. A second request returns the existing one.
The task name starts `TEST-`, includes the CRM reference, and is assigned to
the mapped Asana user with the recorded due time. The request freezes those
fields at the time it is queued. Later CRM edits do not silently rewrite an
already assigned Asana task; staff review changes before another work design
is introduced.

The worker searches the entire approved project for the unique work-request
marker before every creation attempt. If Composio times out after Asana
creates the task, retry finds and links that task. More than one marker match
blocks for review. Provider retries are bounded at eight attempts; a failed
request can be requeued with the enquiry's **Retry Asana work** control or
`sak_retry_asana_work` after its cause is fixed. The CRM integration panel
shows pending/failed delivery and a link once the task is confirmed. Use
**Refresh status** to see a recent worker result.

Asana owns the task's completion status. SAK OS owns the enquiry stage,
qualification, meeting result, engagement, payment and legal decisions.
Completion never advances those CRM fields. A changed Asana assignee or due
date is shown as a review conflict. The one-minute project scan and linked-task
reconciliation recover missed webhooks and detect work tasks moved out of the
test project. Do not retry by manually creating a second Asana task.
