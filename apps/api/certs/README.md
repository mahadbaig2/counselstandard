# Supabase PostgreSQL trust anchor

`supabase-root-2021.crt` is the public Supabase production database CA, not a credential or private key.

Source: https://supabase-downloads.s3-ap-southeast-1.amazonaws.com/prod/ssl/prod-ca-2021.crt

The download endpoint was verified against Supabase Studio's published configuration:
https://github.com/supabase/supabase/blob/master/apps/studio/hooks/custom-content/custom-content.json

Supabase's SSL documentation recommends trusting this certificate and verifying the server hostname:
https://supabase.com/docs/guides/platform/ssl-enforcement

The backend loads this additional trust anchor only for Supabase hostnames. It retains system CAs, certificate validation and hostname verification. `DATABASE_SSL_ROOT_CERT` can supply a different explicit trust anchor when the provider rotates certificates. Never fix a connection problem by disabling verification.
