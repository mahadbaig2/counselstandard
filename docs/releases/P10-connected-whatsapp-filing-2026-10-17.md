# P10 — WhatsApp → CRM → SharePoint → Asana flow review

17 October 2026

## Fixed

- WhatsApp originals are durably queued for SharePoint before OCR. Unreadable scans remain available for staff; OCR retries do not create another document.
- Generated refusal inspection PDFs queue the same verified filing workflow.
- Filing uses only the approved Mahad / SAK OS Campaign Testing folder, checks its parent identity and preserves the legacy Asana attachment-import switch.
- Upload retries recover byte-identical existing files. Mismatched files fail for review. Every successful upload is downloaded and byte-compared before CRM sync is marked complete.
- CRM document links and a SharePoint folder link are saved, and the Asana work-task summary receives the current next action and document links.
- Completed filing jobs discard their duplicate base64 payload. Existing private document/report records follow the application's retention policy.
- Root `.env` sync supports `SHAREPOINT_WHATSAPP_SYNC_ENABLED`; it is enabled locally and on Railway for this test destination.

## Verified

- Full backend suite: 160 tests passed.
- Railway deployed commit 5282873 successfully; API health and frontend both returned HTTP 200.

- Existing live flags enable provider processing, automatic Asana work, agent routing, CPU OCR and outbound delivery.
- The live synthetic PDF `059344a7-7c91-434b-bc17-516ce398bf3b` was uploaded, retrieved byte-identically, linked to the synthetic Mahad enquiry and included in its existing Asana test task.
- This verification did not send a WhatsApp message or change another Asana project.
- Regression coverage includes signed inbound upload, OCR failure preservation, interrupted-upload recovery, checksum mismatch, duplicate prevention, campaign isolation, staff takeover and delayed inspection behavior.

## Remaining acceptance gates

- Meta initially rejected the saved token with error 190. The replacement supplied by the user was validated successfully and saved privately to `.env` and Railway. It remains a temporary credential.
- Two older outbound jobs have uncertain send outcomes and remain in review; do not blindly replay them.
- Public campaign launch is still gated: current inbound handling accepts only configured pilot recipients and synthetic enquiries, and Asana writes remain restricted to project 1219479760596050.
- The one-hour scheduled customer delivery must be tested with a fresh attachment after the token is restored. A provider round-trip test is not evidence of a delivered WhatsApp PDF.
- Both earlier pilot originals were re-downloaded from Meta with matching checksums, queued for the deployed Railway worker, and verified as synced with SharePoint links. Test-folder listing remains bounded by the existing 200-item provider listing and fails for review if pagination is needed; production-scale filing needs a paginated lookup before broad launch.
