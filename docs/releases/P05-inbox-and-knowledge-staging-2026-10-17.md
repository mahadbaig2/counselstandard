# Inbox and knowledge staging — 17 October 2026

## Changes

- WhatsApp-style responsive inbox: contact list, search, unread/assigned filters,
  message bubbles, delivery ticks, per-thread drafts, mobile navigation and takeover.
- Staff replies use a durable idempotency key, assigned-owner checks, pilot allowlist
  and original Meta inbound timestamps for the 24-hour reply window. Retry after
  a lost HTTP response retains the same request key. Unknown Meta send outcomes
  remain review items instead of being sent twice.
- Per-user read cursors are persisted behind the authenticated API. Opening a chat
  does not mark it read for other staff. Browser roles cannot read the cursor table.
- Separate inbound, outbound, agent and OCR workers. LangGraph saves on graph exit;
  its nodes have no external writes and interrupted work replays from durable events.
- Explicit labelled intake fields accumulate as unverified client statements.
  They do not overwrite staff-confirmed facts, approve eligibility or book meetings.
  An existing linked Asana work task receives a replaceable intake summary block,
  preserving other notes and rechecking test-project membership and provenance.
- Management can preview TXT, Markdown, CSV, DOCX and PDF uploads before draft save.
  Unsupported, oversized or truncated input is rejected. Approving is still separate.
- Operations readiness shows queue age, review items and delivery evidence. It does
  not certify token longevity, backup coverage or production readiness.

## Knowledge pack staging

`scripts/import_knowledge_pack.py` validates card hashes and canonical paths. It
stages only SAK customer drafts, preserves review notes/provenance and can embed
drafts without activating them. It rejects attempts to overwrite approved cards.
Confidential source packs and import receipts remain in the ignored local directory.
Other entities, internal commercial registers and raw research are excluded.

The supplied pack was staged on 17 October: 50 SAK cards and 50 vector chunks,
all still drafts; five CAB cards were excluded. Provenance and review notes are
stored separately from customer answer text. Customer question aliases inform
the embedding input but are never returned as answer passages.

Shadow retrieval (without publication) found the expected source in the first
four results above the configured threshold for 92/94 pack questions and 9/10
additional paraphrases. This is retrieval recall on a small test set, not answer
accuracy or production acceptance. Draft exclusion from customer retrieval was
verified. Two terse contact questions and one fee paraphrase need more tuning.

## Verification

141 backend tests passed for the main implementation; 14 focused tests passed
after the intake and search refinements. All 10 dashboard browser tests passed,
including mobile navigation, accessibility, slow-statistics independence and
staff-send retry recovery. Lint, type checks and the production build passed.
The first implementation commit passed GitHub CI and deployed successfully to
Railway. Supabase error-level security advisors reported no issues; explicit
checks confirmed browser roles cannot access the staff read-cursor table.

## Manual release gates

- Management must resolve relevant business conflicts and approve customer wording.
- A production Meta credential and number still require account-owner setup.
- Confirm backup availability and complete an isolated restore drill before rollout.
- SharePoint writes remain disabled; only the authorised Asana test project and
  configured WhatsApp pilot recipients can receive integration actions.
