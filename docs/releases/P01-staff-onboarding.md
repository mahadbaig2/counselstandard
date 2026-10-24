# P01 staff sign-in and onboarding increment

Date: 14 October 2026. PRD coverage: M01 users, permissions and P01 staff login.
Environment: isolated SQLite/Chromium tests, followed by a controlled fictional
smoke check using the existing Supabase project and Railway database.

Management can add a staff member from Profile & account with an existing role.
The backend commits a CRM account and reserved Auth UUID before calling Supabase,
then recovers safely from uncertain provider outcomes. The response distinguishes
email delivered, a private activation link available, and provisioning failure.
Staff set a password and complete their profile before CRM or assistant access.
Managers can change roles, suspend/restore users, resend pending invitations and
prepare password resets. Existing sessions immediately see the current role and
active state. Legacy approved staff bindings import once from Railway's existing
mapping; new staff do not require environment edits.

Automated evidence:

- `npm run test:api`: 56 passed (identity spoofing, manager permission, retries,
  idempotency, onboarding gate, role changes, suspension, manager protection).
- `npm run test:ui`: 15 passed (sign-in persistence, sign-out, onboarding,
  management creation, desktop/mobile layout and accessibility).
- `npm run lint`, `npm run typecheck`, `npm run build`: passed.
- Supabase migration `20261014060945_staff_onboarding.sql`: applied to the
  existing project after transactional validation. Database security advisor:
  no new table finding; pre-existing Auth leaked-password-protection warning.
- Controlled fictional smoke: real Supabase Auth account and private link were
  created; activation, password setup/sign-in, JWT session binding, onboarding,
  role enforcement and suspension passed against Supabase PostgreSQL. No email
  was sent. Temporary test identity and CRM row were removed; audit retained.

The live mail delivery path was not exercised. Supabase's default mailer limits
recipients without custom SMTP. Management can copy the private setup/reset link
when email cannot be delivered; a custom sender is needed for ordinary delivery
to arbitrary staff addresses. No custom SMTP exists in this project today.

Real Claude and ChatGPT client journeys and Mahad's manual review remain open
under P01-M01–M04. This record does not claim those gates accepted.
