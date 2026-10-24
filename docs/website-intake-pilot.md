# Website enquiry and refusal upload pilot

The website persists a submission before handing it to the authenticated CRM
endpoint. The submission UUID is the idempotency key. The CRM commits the enquiry,
conversation, website link, Asana job and greeting job in one transaction.
The selected website service is retained across the 89-service catalogue and
GENERAL enquiries. `website_services.json` is the validated catalogue snapshot;
update it with the website catalogue when adding services.

By default only the configured pilot recipients are eligible. Public operation
requires `CRM_PUBLIC_HANDOFF_ENABLED=true` on the website and
`WHATSAPP_PUBLIC_INTAKE_ENABLED=true` on the CRM, in addition to both intake
switches. Public CRM handoff was enabled on 21 October 2026; first-contact template sending remains separately disabled.
Non-pilot enquiries then use `WEB-` references and live records; approved test
contacts retain `TEST-WEB-` references. Asana remains scoped to the approved project.
An already-linked active WhatsApp conversation is preserved. The new enquiry and Asana task are saved, with staff association review required. Website interest does not establish advertising attribution.

The website stores the returned canonical enquiry reference. Its durable pending
outbox is retried by an authenticated endpoint, woken by Railway once per minute.
The drain also picks up consented production database inserts from
`CRM_INTAKE_START_AT` onward, subject to the pilot recipient filter. It does not
automatically contact historical or preview enquiries.
Permanent validation/association failures and exhausted retries require review.
Repeating a website request cannot bypass that review state. Consent is checked
again before handoff. Replies to the conversation explicitly bound during website
intake remain attached to its canonical enquiry and are deduplicated.
Meta acceptance and delivery are separate message states. An uncertain send is
not automatically repeated.

## Configuration

CRM ignored `.env`: WEBSITE_INTAKE_ENABLED, WEBSITE_INTAKE_TOKEN,
WEBSITE_GREETING_ENABLED, WEBSITE_GREETING_TEMPLATE, WEBSITE_GREETING_LANGUAGE, WEBSITE_GREETING_BODY,
WEBSITE_RETRY_URL and WEBSITE_RETRY_TOKEN. Existing environment sync installs
these on Railway.

Website ignored `.env`: CRM_HANDOFF_ENABLED, CRM_PILOT_RECIPIENTS, CRM_INTAKE_URL,
CRM_INTAKE_TOKEN, CRM_INTAKE_START_AT and CRON_SECRET. Install these in the website Vercel project;
CRM_INTAKE_TOKEN must match WEBSITE_INTAKE_TOKEN, and CRON_SECRET must match
WEBSITE_RETRY_TOKEN. Deploy after configuration changes.

Apply website migration `20261020100000_crm_handoff.sql` before enabling the
handoff. Its columns were verified in the hosted website database on 20 October
2026. Existing website enquiry access controls remain in place.

## Refusal uploads

Readable, identifiable UK refusal letters in ordinary chats receive a preliminary
document reading after OCR. Up to three refusal excerpts must match the extracted
source exactly. The response asks for the decision receipt date and explains that
professional review is still needed. The enquiry and Asana summary are updated.
Staff takeover, unreadable/truncated documents and a closed reply window stop
automatic delivery. Unrelated uploads do not enter this workflow.

Verified campaign conversations retain their separate scheduled PDF inspection.
An ordinary website submission or attachment does not activate that offer.

## Verification — 21 October 2026

WordPress and Next.js browser submissions were saved and synced into separate
CRM enquiries and Asana tasks, labelled with their website source and TEST-WEB
references. WordPress retains Elementor submissions and a durable queue; Next.js
retains Supabase rows. The configured Asana destination is still Test project
(1219479760596050). The public WordPress domain has not moved to Next.js.

WEBSITE_GREETING_ENABLED=false holds template messages while Meta approval is
pending. A verified open 24-hour window permits a normal text acknowledgement,
rechecked at send time using original inbound timestamps for the same business
number and recipient, including archived cases. Website submissions themselves
never open or extend that window. Existing active case associations require
staff review. Uncertain previous sends must never be replayed automatically.

The 20 October records below are historical acceptance evidence.

## Final Test — hosted browser acceptance

On 20 October the user authorised a visible test named Final Test. It was
submitted through the Next.js enquiry form for ST-028. The website returned
`TEST-WEB-5d274d4d-96f5-4072-9c69-355fcc86d6e4` and persisted `crm_status=synced`.
CRM enquiry: `1153c44d-e383-4d81-ad7e-bf36dff55cf6`.
The worker automatically created Asana task `1219685539245666` in approved project
`1219479760596050`; the task was then renamed Final Test as requested. The CRM
next action was set to Final Test through the audited service. The pre-existing
contact name was preserved.

The website notification was provider-accepted. Meta rejected the separate
greeting attempt; its job is in review and the template remains PENDING.
No WhatsApp delivery is claimed. Do not automatically replay an uncertain send;
review this rejection and template approval before explicitly retrying.
