# Automatic replies, vector knowledge and inbox performance

## Implemented

- Configurable automatic replies for routine text enquiries, including general
  refusal-intake clarification. Unknown or consequential questions create a
  staff review item and an automatic handoff acknowledgement. Legal drafts and
  attachment analysis remain internal.
- Supabase pgvector ingestion and search in `knowledge_private.chunks`, with
  1536-dimensional embeddings, source-version checks, approval gates, HNSW
  indexing, and mock-only retrieval restrictions.
- Management text ingestion, source approval/re-indexing, retirement and search
  previews. Three clearly fictional sources were embedded for the pilot; no
  real company documents or client files were ingested.
- Independent inbox loading, no unnecessary knowledge/run downloads in the
  inbox, visited-message caching and visible-tab refresh. Staff identity is
  reused within a request without removing live session/revocation checks.
- Separate WhatsApp and provider processing lanes, separate Asana reconciliation,
  prioritised outbound jobs, and single-query dashboard counters.
- GitHub About description, topics and homepage updated; README redesigned with
  a branded SVG banner, architecture, features, setup and pilot boundaries.

## Deployment and verification

Code commits: `5dc8e88`, `691fcf0`.
Railway deployed successfully. Vercel serves the new knowledge controls.
The schema migration `20261017052331` was applied and recorded in Supabase.
Private-table RLS is enabled; `anon` and `authenticated` have no SELECT rights.
Supabase security advisors reported no error-level issues.

The API was initially in US Virginia (`iad`) while the Supabase database is
in Tokyo. The API was moved to a single Singapore replica
(`asia-southeast1-eqsg3a`), retaining the existing hostname and database.

Two signed synthetic inbound messages were tested against the deployed system:

| Input | Outcome | Before region/queue adjustment | After |
| --- | --- | --- | --- |
| I need more info about refusals | Automatic clarification; no staff approval; delivered | 32.37 s | 12.28 s |
| When is your office open? | Source-backed fictional answer; TEST ONLY prefix; no staff approval; delivered | 60.31 s | 30.35 s |

Times are CRM event creation to the stored Meta-send timestamp, not the user's
device receipt time. The messages were submitted together to the same test
conversation, so the second includes queue time. These are two pilot samples,
not a latency SLA or general load benchmark. Replies still take measurable time.
Meta delivery webhooks confirmed both messages in both tests were delivered.

Mock semantic retrieval returned the office-hours passage in about 1.75 seconds
in the local-to-hosted smoke check. Mock sources were excluded from non-test
queries, and a retired source was immediately excluded before being restored
to its approved pilot state.

## Tests

- Full backend suite: 134 passed.
- Final queue/automatic-reply/WhatsApp regression selection: 26 passed.
- Dashboard and staff browser tests: 14 passed, including a blocked-statistics
  test proving that inbox messages render independently.
- Follow-up screen test passed after one transient Chromium screenshot failure.
- Frontend production build, TypeScript and ESLint passed.
- Main implementation GitHub CI passed; later run results remain available in Actions.

## Remaining boundaries

Only the two authorised Meta test contacts are enabled. Automatic replies apply
after the configured activation timestamp; historical drafts were not approved
or sent. SharePoint writes remain disabled, Asana writes remain restricted to
the test project, and no Meta publication or production-number change was made.

Real company knowledge must be supplied and reviewed later. Embedding and model
calls use the configured provider and may incur normal API usage charges.
Temporary Meta credentials still expire. Baidu GPU OCR remains undeployed;
the CPU fallback remains active.
