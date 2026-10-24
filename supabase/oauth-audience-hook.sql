-- Apply once in the project's SQL editor, then select this function as the
-- Custom Access Token hook in Authentication > Hooks. This project uses SAK OS
-- as its OAuth resource. Ordinary staff login tokens retain their normal audience.
CREATE OR REPLACE FUNCTION public.sak_oauth_access_token_hook(event jsonb)
RETURNS jsonb
LANGUAGE plpgsql STABLE
SET search_path = ''
AS $$
DECLARE
  claims jsonb := event->'claims';
  client_id text := coalesce(event->>'client_id', claims->>'client_id');
BEGIN
  IF client_id IS NOT NULL AND client_id <> '' THEN
    claims := jsonb_set(claims, '{aud}', '"https://sakos-production.up.railway.app/mcp"'::jsonb);
  END IF;
  RETURN jsonb_build_object('claims', claims);
END;
$$;
GRANT USAGE ON SCHEMA public TO supabase_auth_admin;
GRANT EXECUTE ON FUNCTION public.sak_oauth_access_token_hook(jsonb) TO supabase_auth_admin;
REVOKE EXECUTE ON FUNCTION public.sak_oauth_access_token_hook(jsonb) FROM PUBLIC, anon, authenticated;
