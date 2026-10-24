# P01 OAuth implementation evidence

Scope: assistant authentication and compatible stateless MCP transport for P01.
Supabase handles the OAuth authorization server and token lifecycle. SAK OS
publishes resource discovery, validates asymmetric JWTs against its fixed issuer
and exact resource audience, maps Auth UUIDs to administrator-approved CRM staff
IDs, checks live hosted sessions and roles, and filters/authorizes business tools.
Assistant audit attribution comes from the mapped staff and approved OAuth client.

The consent page signs in with individual staff credentials, displays the client,
callback and delegated permissions, and supports explicit approve/deny. It uses
only the publishable key and keeps its login session in memory. The deployed
dashboard's fixture persona authentication remains outside this increment.

Validation in the local implementation environment:
- Python suite: 42 passed, one upstream TestClient deprecation warning.
- TypeScript check: passed with incremental output disabled.
- Targeted lint: passed for the new consent UI and connection guides.
- Browser journeys added for missing request/configuration, login and explicit
  approval/denial, and mobile overflow. Execution remains blocked: both Turbopack
  and a lower-concurrency Webpack retry hit Windows system-resource/heap failures
  during server startup, before any test could run. No browser pass is claimed.
- Hosted setup and connection verification are recorded below.

Manual P01-M01 through M04 and reviewer acceptance remain pending. Protocol and
signed-token tests do not establish real Claude/ChatGPT connectivity.

Recovery: revert the application increment if required; do not reset CRM data.
OAuth is enabled after its hosted configuration checks. Shared MCP tokens are
limited to isolated test mode and must not be re-enabled as a hosted workaround.

## Hosted configuration check — 2026-10-13

The access-token audience hook was applied to hosted Supabase as migration
`20261013095951_sak_oauth_audience_hook` and enabled in Auth Hooks. Its SQL is
recorded in `supabase/migrations/20261013095951_sak_oauth_audience_hook.sql`.
Verification confirmed OAuth audience routing, ordinary login audience preservation,
and no function execution permission for anonymous or authenticated browser roles.

Mahad's individual manager account was provisioned and mapped by Auth UUID to a
separate active CRM staff record with `role-management`. Hosted staff sign-in and
`/api/auth/staff` returned success. No passwords or client secrets are recorded here.

Claude previously reused ChatGPT's OAuth client with a different callback, producing
`invalid redirect_uri`. A separate public PKCE client now uses its exact callback
`https://claude.ai/api/mcp/auth_callback` and is approved in Railway's client map.

ChatGPT's later token exchange failed with:
`invalid authentication method: client is registered for 'client_secret_basic' but 'none' was used`.
A replacement public PKCE client and connector named `SAK OS PKCE` were created,
using token authentication `none`, no secret, and the exact callback shown by ChatGPT.
Railway's approved client map now contains the replacement and Claude clients.
The previous confidential ChatGPT client is no longer approved by the MCP backend.
Claude connectivity and manual P01 acceptance still require verification.

ChatGPT verification succeeded on 2026-10-13: the replacement connector displayed
`ukvisaimmigration96@gmail.com` under Connected accounts with OAuth authorization.
Supabase logs recorded `/oauth/token` HTTP 200 at 10:30:20 UTC. Railway then
recorded MCP HTTP 200 initialization/tool discovery and HTTP 202 notifications.
This proves connection setup; business read/write acceptance is still pending.

Claude verification also succeeded: SAK-OS displayed `Connected` after manager
sign-in and explicit consent, using its separate public PKCE client and callback.
Both assistants now complete OAuth connection setup. Manual business read/write,
revocation and reverse-client parity acceptance remain pending.
