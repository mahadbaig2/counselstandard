# Assistant CRM browsing — 2026-10-13

User verification confirmed both ChatGPT and Claude OAuth connections work.
ChatGPT reported that it could fetch an enquiry only after receiving its ID.
The MCP catalog now adds enquiry list/search, audit history, active services,
and active staff lookup. Existing create, assign, next-action and stage-update
tools remain available. Both assistants receive the same role-authorized catalog.

`sak_list_enquiries` accepts search, stage, owner, priority, service code, contact,
limit and offset. Omitting filters lists recent enquiries. It returns `items`,
`total`, `limit`, `offset` and `next_offset`; follow the latter until null to
retrieve all matches. Search covers references, request/summary/next-action,
contact name/email/phone and service code/name. Web and MCP share these filters
and stable ordering. Page size is 1–100; pagination supports the full collection.

Capabilities now report a database count rather than the length of a capped page,
and describe the current staff's actual tools and filters. Contact search supports
empty queries and offset pagination. Management now includes `contacts:read`;
the hosted role change was independently SELECT-verified and its repeatable SQL
is saved in `supabase/manager-contact-access.sql`. Other staff permissions,
OAuth checks, audit attribution and stale-update protection remain enforced.

Validation: backend suite passed 50 tests, including search/filter combinations,
pagination without overlap, counts beyond 100 records, empty results, web/MCP parity, lookup tools, invalid
parameters, restricted-role discovery/write denial, and existing CRM journeys.
One existing upstream Starlette TestClient deprecation warning remains.

After the GitHub-triggered backend deployment, refresh tools for ChatGPT's
`SAK OS PKCE` connector and refresh/reconnect Claude's `SAK-OS` connector if its
catalog is cached. Connection success alone does not sign off the full manual
P01 read/write/revocation and reverse-client acceptance matrix.

Supabase security advisors reported the existing intentionally closed Data API
tables and existing disabled leaked-password protection. No new database schema
or Data API grants were introduced. The existing password-protection finding is
documented at https://supabase.com/docs/guides/auth/password-security#password-strength-and-leaked-password-protection.
