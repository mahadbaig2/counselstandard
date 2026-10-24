-- Keep the backend's existing database login intact. The Railway business API
-- owns per-user permissions; Supabase browser API roles have no CRM privileges.
REVOKE ALL ON TABLE public.organizations, public.roles, public.users, public.services,
  public.contacts, public.contact_channels, public.enquiries, public.audit_events,
  public.idempotency_records FROM PUBLIC, anon, authenticated;

-- Supabase's administrative event trigger must not be callable via public RPC.
-- Revoking EXECUTE does not remove the DDL event trigger or its automatic RLS.
DO $$
BEGIN
  IF to_regprocedure('public.rls_auto_enable()') IS NOT NULL THEN
    REVOKE EXECUTE ON FUNCTION public.rls_auto_enable() FROM PUBLIC, anon, authenticated;
  END IF;
END;
$$;

CREATE INDEX IF NOT EXISTS idx_users_role_id ON public.users(role_id);
CREATE INDEX IF NOT EXISTS idx_contact_channels_contact_id ON public.contact_channels(contact_id);
CREATE INDEX IF NOT EXISTS idx_enquiries_contact_id ON public.enquiries(contact_id);
CREATE INDEX IF NOT EXISTS idx_enquiries_service_id ON public.enquiries(service_id);
CREATE INDEX IF NOT EXISTS idx_enquiries_owner_id ON public.enquiries(owner_id);
CREATE INDEX IF NOT EXISTS idx_enquiries_created_at ON public.enquiries(created_at DESC);
