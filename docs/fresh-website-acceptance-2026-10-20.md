# Fresh website acceptance test — 20 October 2026

This is a synthetic, interactive acceptance test, not a completed client matter.

## Recorded evidence

- Archived the 11 explicitly marked test enquiries. All 83 existing conversation messages were retained. Active enquiry count was zero before the new submission.
- Submitted the hosted Next.js enquiry form through its UI with name **Final Test**, service **ST-028**, and the authorised test phone.
- Website reference: `TEST-WEB-e87b313e-8ea0-4112-b6a7-49b1f6750d76`.
- CRM enquiry: `3029ff75-fd6e-44eb-91c1-8176cbb77a6d`.
- [Asana Final Test](https://app.asana.com/1/392026614810929/project/1219479760596050/task/1219686124769086) was created automatically in the approved test project. Renaming it to Final Test and placing it in 01 New intake were explicit test setup actions.
- The actual notification was opened in **fdo@saklawchamber.com** in Outlook. Received timestamp displayed: **20 October 2026, 4:10 PM PKT**. Its body contains the matching website UUID `e87b313e-8ea0-4112-b6a7-49b1f6750d76`. This is mailbox receipt evidence, not merely a provider send response.
- The homepage WhatsApp link targets `https://wa.me/923111222096`.
- The user initiated WhatsApp from the authorised test phone. The first reply is recorded as **delivered** by Meta. It joined the same website enquiry, which moved to Contact in progress.
- Subsequent received messages recorded refusal date “yesterday”, application date “2 September”, and visa type “Work visa”. These are the actual received test inputs; they differ from some suggested test scripts.
- Asana's intake summary contains the same CRM reference and captured conversation facts.

## Findings and fixes

1. Added reversible test archival with retained history, active-thread uniqueness, stopped jobs, and audit entries.
2. Website-origin enquiry records now display their linked WhatsApp chat.
3. Fixed successive website-lead replies: the second message previously violated the one-resource-per-enquiry constraint. Message-level deduplication now uses the conversation message ID. Replayed the already received failed event; it completed and its reply was delivered.
4. Selected visit-refusal service codes seed the visitor visa type for new website conversations; explicit client corrections remain available.
5. Added consultation-request recognition ahead of additional intake questions. The reply requests preferences and states that staff must confirm availability. It does not invent a booking.
6. The first “Tomorrow at 3pm” exposed a missing preference handler. Added contextual preference capture and Pakistan-time wording. After deployment `dc60432`, the repeated live message saved the preference and its acknowledgement was delivered. Targeted tests: 24 passed.

## Consultation checkpoint

- User explicitly chose a synthetic **work-visa refusal** consultation for **21 October 2026 at 3 PM Pakistan time**. The original website service selection remains preserved.
- Staff UI transitions verified: Qualification pending → Qualified ready for meeting → Meeting booked. Qualification text explicitly states this is synthetic, with no legal assessment or real appointment.
- Asana received the conversation preference automatically. Its section was moved manually to **07 Meeting booked**; automatic CRM-stage-to-Asana-section movement is **not verified and remains a gap**. The existing Asana description also retained an older next action at this checkpoint.
- Additional screenshots: `10-consultation-request.jpg`, `11-asana-consultation-request.jpg`, `12-qualification-pending.jpg`, `13-qualified-test.jpg`, `14-test-meeting-booked.jpg`, `15-asana-test-meeting-booked.jpg`.

## Still open

### Simulated meeting outcome — 20 October, 4:50 PM PKT

The user selected “Meeting completed; client wants a proposal.” The CRM transition to Meeting completed succeeded with an explicit synthetic-only outcome, and a proposal-review next action. No actual meeting took place. Asana was manually moved to 08 Meeting outcome and hand-off with a matching test-only comment; this is not evidence of automated stage propagation. A non-binding draft fixture is in `docs/final-test-proposal-DRAFT.md`.

Screenshots: `16-simulated-meeting-outcome.jpg` and `17-asana-simulated-outcome.jpg`.

### Simulated proposal approval — 20 October, 5:00 PM PKT

User explicitly chose “Simulate approval of the test proposal.” The management UI saved Decision engagement / Approved, with a basis restricting approval to the synthetic fixture. No real fees, payment, offer, contract or engagement were approved. Asana was manually moved to 09 Escalation and approval with a matching comment. Client acceptance and conversion remain untested.

Screenshots: `18-simulated-proposal-approved.jpg` and `19-asana-simulated-approval.jpg`.

### Customer notification gap and fix

The user correctly reported that internal approval had not sent a WhatsApp proposal. On explicit request, staff takeover was used to send the synthetic proposal to the authorised test phone. The chat shows **delivered at 5:04 PM PKT**, with screenshot `20-whatsapp-test-proposal.jpg`. No real fee or payment request was sent.

Added an explicit customer-message field and “Approve & queue WhatsApp proposal” option to the approval screen. The internal decision is never used as customer copy. The proposal send is queued in the same transaction as approval, checks recipient restrictions and the reply window, and rechecks approval before sending. Existing approvals can be sent through the linked staff chat. The manual test send proves the existing transport; the newly added approval-to-send path has automated coverage and requires a subsequent live acceptance run.

### Client acceptance and synthetic closure

The same conversation received “I accept the test proposal” at **5:09 PM PKT**. A staff acknowledgement was delivered. The CRM was closed with disposition Converted and a reason explicitly excluding any real meeting, contract, payment or client engagement. The record remains a test record. Asana was manually moved to 11 Closed or hand-off complete and its Completed checkbox was verified checked.

Screenshots: `21-simulated-conversion.jpg`, `22-asana-test-closed.jpg`. Code `ea64781` was verified deployed successfully on Railway and ready on Vercel. TypeScript, targeted lint and proposal queue/revocation checks passed.

This completes the assisted synthetic state journey, **not an unattended end-to-end acceptance pass**. Outstanding: automatic Asana lifecycle propagation, initial website greeting template approval/delivery, a live test of the new approval-to-send option, and document/SharePoint verification in this run.

- The automatic website greeting was rejected; the configured Meta template remained pending. User-initiated conversation success does **not** establish successful form-initiated greeting delivery.
- The website service is a visit-visa refusal service, while the user later said “Work visa”. Staff must reconcile the requested service before quoting or booking.
- Test-only booking, simulated meeting outcome and simulated management approval are recorded; actual professional availability, client acceptance and closure have not yet been verified in this interactive run.
- No uploaded document was part of this run; it does not prove SharePoint attachment receipt or retrieval.
- User reported accidentally sending and deleting a message manually from the business number. That message is excluded from automated-response evidence.

Local screenshots and the archive manifest are in `output/fresh-final-test/`. They are not committed because they include mailbox and conversation content.

### Automatic Asana lifecycle follow-up — 20 October, 5:59 PM PKT

The previously outstanding CRM-to-Asana stage propagation is now implemented and deployed. A separate synthetic enquiry passed automatic stage movement through intake, qualification, meeting and closure on one Asana task. Closure also completed the task and cleared its deadline. See [the sync behaviour and verification record](asana-lifecycle-sync.md). This closes that specific gap; it does not change the other acceptance limitations above.

