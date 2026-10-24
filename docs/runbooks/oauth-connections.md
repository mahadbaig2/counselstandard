# Staff OAuth connections

The backend is an OAuth resource server. Supabase handles authorization codes,
PKCE, client registration and token refresh. SAK OS hosts the staff sign-in and
consent UI at `https://sak-os.vercel.app/oauth/consent`.

## Hosted setup

1. In Supabase Authentication > OAuth Server, enable OAuth 2.1. Set the Site URL
   to `https://sak-os.vercel.app` and Authorization Path to `/oauth/consent`.
   Enable dynamic registration, or pre-register each assistant with its exact
   callback URI from that assistant's setup screen. Do not guess callback URIs.
2. Use an active asymmetric ES256 or RS256 signing key. HS256 tokens are denied.
3. Apply `supabase/oauth-audience-hook.sql` and enable that function as the
   Custom Access Token hook. OAuth tokens must have audience
   `https://sakos-production.up.railway.app/mcp`. Ordinary staff login tokens keep
   audience `authenticated`. This hook assumes this project serves only the SAK
   OS OAuth resource; adapt the client-specific audience routing before sharing
   the project with another OAuth resource. Preserve any existing hook logic.
4. The first manager login requested by Mahad is mapped to its own CRM record.
   Existing explicit `SUPABASE_STAFF_MAPPING` bindings are imported into
   `staff_accounts` at backend startup. After that, a manager uses **Profile &
   account → User management** to add a person with name, email and an existing
   role. The backend creates the CRM row and Supabase Auth identity with a
   reserved UUID, and binds them in the database. No new Railway variable,
   Supabase dashboard action or infrastructure account is needed for each user.
5. Set Railway `SUPABASE_URL`, `SUPABASE_PUBLISHABLE_KEY`,
   `SUPABASE_SECRET_KEY`, `APP_PUBLIC_URL`, and `MCP_PUBLIC_URL` once for the
   application. Keep the secret key on Railway only; the browser receives only
   the publishable key from `/api/auth/config`. Provisioning fails closed when
   the secret is missing or invalid.
   The public key must be a publishable key. The consent page fetches this public configuration from `/api/auth/config`,
   so Vercel does not need additional secrets or environment variables.
6. Register/create the assistant connection, then copy its client UUID from
   Supabase OAuth Apps into Railway `MCP_OAUTH_CLIENTS`, e.g.
   `{"<chatgpt-client-uuid>":"chatgpt_mcp","<claude-client-uuid>":"claude_mcp"}`.
   Unlisted clients cannot call MCP business tools. Client names are labels;
   approve only the expected client and its exact callback.
7. Ensure the backend database login can read `auth.sessions` for live session
   revocation checks. Use its existing administrative connection for the pilot;
   a dedicated login requires explicit schema USAGE and column SELECT privileges.
   Do not expose `auth.sessions` to browser roles or the Data API.

Deploy application code through GitHub. The backend must deploy these changes as
well as the Vercel frontend. Hosted settings are not supplied by a Git push.

## Verification

- `/.well-known/oauth-protected-resource/mcp` identifies the exact MCP resource
  and the Supabase `/auth/v1` issuer.
- Supabase's `/.well-known/oauth-authorization-server/auth/v1` must publish valid
  metadata. The backend's root authorization discovery route delegates to it.
- An unauthenticated `/mcp` call returns 401 with a resource metadata challenge.
- Sign in and explicitly approve or deny the requesting client on the consent UI.
- A revoked session, expired/wrong-audience token, unlisted client, unmapped user
  or inactive CRM user must fail. Tools and writes use current CRM role permissions.
- Complete fictional read/write and reverse-client parity checks and inspect the
  actual actor/client audit trail before signing off P01.

Shared bearer tokens and the persona selector work only in isolated test mode.
Hosted CRM routes require a live Supabase bearer token and a database binding.
Onboarding must finish before CRM operations or AI connection access.

Use **Suspend access** in User management to block a staff member immediately;
web and MCP requests recheck active status and role against the database. For a
pending invitation, use **Retry setup** or **Resend invitation**. For an active
account, use **Send password reset**. A provider timeout preserves the reserved
Auth UUID; retry never generates a second CRM user. A manager cannot remove their
own management access or the last active manager. Revoke sessions in Supabase
as part of offboarding if the person also uses other Supabase apps.

Supabase's built-in mailer may only deliver to project team addresses and is
rate limited without custom SMTP. When it cannot deliver, the manager receives a
private setup or reset link to give directly to the staff member through an
approved private channel. The link is returned once in a `no-store` response;
it is not persisted in the CRM or its audit log. Do not add CRM staff as Supabase
project team members merely to make mail delivery work: that grants cloud
administration access. Custom SMTP can later enable ordinary email delivery.

## OAuth client authentication troubleshooting

`invalid redirect_uri` means the requesting assistant's callback does not exactly
match its registered OAuth client. Use separate clients for Claude and ChatGPT;
copy the callback from the actual assistant setup screen.

For a client configured with token endpoint authentication `none`, register a
public PKCE client in Supabase and leave the assistant's secret blank. A confidential
client requires its matching secret and `client_secret_basic` or `client_secret_post`.
Do not mix these modes. Supabase client type cannot be changed after creation;
create a replacement client and update the assistant and Railway client map together.

The current ChatGPT setup uses the replacement connector `SAK OS PKCE`, public
client `501d77d8-2e42-48a6-82dd-7c25dd4c74ad`, token authentication `none`.
Claude uses public client `2c942662-dc82-47ca-80be-2fc3de2df917`.
Only these two client IDs are approved in Railway `MCP_OAUTH_CLIENTS`.
