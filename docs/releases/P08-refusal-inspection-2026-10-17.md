# UK refusal inspection pilot

The existing pilot recipient and Asana project restrictions remain in force.

## Configuration

- `REFUSAL_INSPECTION_ENABLED=true` enables future campaign intake and automatic reports.
- `REFUSAL_INSPECTION_DELAY_MINUTES=60` schedules delivery one hour after the first upload reaches the CRM. The worker sends when due and ready; this is not a guarantee of delivery at an exact second.
- `REFUSAL_CAMPAIGN_IDS` accepts comma-separated parent campaign IDs.
- `META_MARKETING_ACCESS_TOKEN` must be able to read those ads (`ads_read`). It is separate from the WhatsApp messaging token.
- Alternatively, `REFUSAL_CAMPAIGN_AD_IDS` accepts individual ad source IDs without an ad-to-campaign API lookup.
- Campaign offers require a verified referral on the first message of a new WhatsApp conversation. Explicit UK-refusal wording alone identifies a general enquiry, not campaign eligibility. An ad click in an existing conversation does not replace its context.
- Campaign routing expires after 24 hours, ends after the report is sent, and is disabled on clear topic changes or a subsequent referral. Legacy inferred campaign flags are not accepted. Queued acknowledgements and reports recheck campaign eligibility before sending.

These keys are in `.env.example` and the Railway environment sync allowlist. Put real values only in ignored `.env`. Run the existing environment synchroniser after saving (or use its existing watch mode).

## Workflow

Signed Meta referral → persistent enquiry context → concise service introduction and name request → JPEG/PNG/PDF uploads → existing OCR → one durable job per upload batch → verified source excerpts → one-page preliminary inspection PDF → Meta document upload and send → service consultation invitation in the document caption.

The first attachment starts the one-hour clock. Up to ten uploads received before preparation are grouped. The PDF is stored privately in the job payload with its hash; no public document URL is created. Audit records, agent activity and the enquiry summary record scheduling and delivery. Original uploads still use the existing OCR/document pipeline.

The analyser selects up to three exact excerpts. It cannot generate remedies, legal strategy, probabilities or deadlines for automatic delivery. The PDF explicitly identifies automated extraction and the need for professional assessment. This is a preliminary inspection, not an official decision or a legal opinion.

## Failure and delivery controls

Incomplete extraction, truncated PDFs, non-refusal files, ungrounded model output, closed reply windows and staff takeover stop automatic delivery and surface in the existing job review queue. Reports already accepted by Meta are not resent. An uncertain network outcome requires a deliberate retry after checking the recipient's chat. Document retries reuse the original PDF and media ID.

## Verification

Synthetic tests cover attribution, one-hour scheduling, upload batching, unreadable inputs, takeover, PDF layout/page count, exact-evidence validation and idempotent sending. No customer message is sent by these tests. A real test-number attachment journey remains a separate delivery acceptance test.

## Launch requirements

Campaign IDs and an authorised ads-read token (or explicit ad IDs) are required before generic ad messages can be attributed. Existing Meta production credentials, publication/business-number setup and recipient restrictions still apply. This feature does not open the CRM to unrestricted campaign traffic.
