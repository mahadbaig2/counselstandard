# P11 — Public WhatsApp intake preparation

19 October 2026

## Delivered

- Added `WHATSAPP_PUBLIC_INTAKE_ENABLED` as a backend-only switch. Default remains false. Configuration rejects enabling it with the known Meta test-number ID.
- New non-pilot senders create real contacts/enquiries and conversations when public mode is enabled. Pilot senders remain synthetic. Conversation history, staff replies, approval handling, automatic Asana tasks and document filing support real WhatsApp enquiries consistently.
- Existing Asana project and Mahad / SAK OS Campaign Testing destination retained, explicitly approved by the user for launch.
- Removed the 200-file listing dependency from WhatsApp filing. Uploads use unique deterministic paths with conflict mode fail; recovery downloads and byte-verifies the exact path. Original Asana attachment import is unchanged.
- Dashboard distinguishes public intake enabled from pilot-only mode.
- Added `python -m scripts.check_campaign_readiness --railway`: read-only configuration and Meta access checks, with separate manual acceptance requirements. A passing configuration check does not prove ad-to-delivery acceptance.
- Disabled mock knowledge in local and Railway configuration. Stored the replacement temporary Meta token privately.

## Verification

- Full backend suite: 162 passed; three additional readiness checks passed separately.
- TypeScript check passed.
- Live synthetic inspection: model evidence selection, PDF rendering and Meta PDF upload passed. No customer message sent.
- Live synthetic document 5459d986-8335-487a-9f90-2a5a24e68dec: SharePoint upload/download verification and Asana summary update passed.
- Existing pilot behaviour remains default; no ads published and no public traffic enabled.

## Manual launch boundary

The user explicitly requested keeping Meta's test number connected. Its phone-number ID remains 1380844311777429. Public intake remains false. The temporary token is valid at verification time but is not a durable launch credential.

Before ads: connect the intended real WhatsApp Business number and durable credential, verify subscriptions/delivery, enable public intake, and run a real ad-referral journey through the one-hour report delivery. Staff escalation coverage, backup recovery and expected campaign-volume acceptance still need confirmation. Two historic uncertain sends remain in review; do not automatically replay them.
