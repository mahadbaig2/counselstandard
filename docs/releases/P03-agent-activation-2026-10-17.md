# Stitch workspace and supervised agent activation — 17 October 2026

## Delivered

The supplied Stitch export informed the management dashboard, dark-plum
navigation, intake table/dossier styling and three-column WhatsApp inbox.
Cards show CRM metrics with separate live/pilot cohorts. Conversation identity,
next actions, approval proposals and runtime configuration come from backend
responses. Illustrative confidence, uptime, client records and claims from the
design export were not copied into production as facts.

Reception, refusal, CRM, knowledge and casework are named LangGraph nodes with
a supervisor gate. Recorded enquiry context is supplied alongside conversation
history and approved knowledge. Refusal and casework output stays internal:
reviewing it cannot queue an external message. Other draft types require an
explicit staff decision before the controlled Meta service sends them.

## Hosted verification

- Vercel serves the new Stitch stylesheet at the public CRM URL. The public
  health proxy returns 200/healthy. Railway deployment of commit `a5666fa`
  succeeded.
- All five specialist routes produced real drafts using the configured model.
  A synthetic checkpoint was written, read and removed in the private
  PostgreSQL schema.
- Six signed synthetic callbacks were accepted by the deployed Railway
  callback: five text routes and one image. All six events reached `done`.
  The text routes produced five `awaiting_approval` runs, with internal-review
  kinds for refusal and casework.
- A generated image containing “SAK OS OCR PILOT” was uploaded to the configured
  Meta test number's media store. The Railway worker downloaded it, extracted
  that text with CPU OCR, marked the message `extracted`, and produced a sixth
  supervised reception draft. No client document or SharePoint write was used.
- One neutral system-test message was sent only to the authorised pilot contact.
  Meta accepted it, and Mahad confirmed receipt in this chat. The subsequent
  delivery check confirmed the stored transport state is `delivered`, providing
  webhook evidence alongside the recipient confirmation.
- Routing, private checkpoints, CPU OCR and supervised outbound are enabled on
  Railway. The token is held in the ignored root environment and synced to
  Railway; its value is not recorded here.

## Validation

- Production frontend build and TypeScript checks passed.
- Changed frontend files passed ESLint.
- Eight browser tests passed, including intake/save/audit behavior, restricted
  users, error states, dashboard/inbox rendering, keyboard navigation, responsive
  layouts at 390–1440px and automated accessibility checks.
- The full backend suite passed 125 tests. Following the internal-review change,
  33 focused agent/configuration tests passed, including no-send legal review
  and exact pilot-recipient configuration restrictions.

## Still bounded

This remains a synthetic pilot, not general customer access. The Meta app was
not published or switched to the production business number. Temporary tokens
still expire. Only Asana project `1219479760596050` may receive writes.
SharePoint writes remain disabled under the existing user instruction. Baidu
GPU OCR has no deployed worker; CPU OCR is the functioning fallback. Approved
knowledge must be imported and reviewed before the knowledge agent can rely on
it. The supervisor is a mandatory review gate, not an autonomous legal reviewer.

The remaining broader product work includes a production document destination,
website intake, expanded legal/casework procedures, and real-client acceptance.
Enabling the current specialists does not imply those workflows are complete.
