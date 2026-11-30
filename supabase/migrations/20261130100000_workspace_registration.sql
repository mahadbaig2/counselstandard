CREATE TABLE public.firm_registrations (
  user_id varchar(64) PRIMARY KEY REFERENCES public.users(id),
  organization_id varchar(64) NOT NULL UNIQUE REFERENCES public.organizations(id),
  acknowledgement_version varchar(64) NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now()
);
ALTER TABLE public.firm_registrations ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON public.firm_registrations FROM PUBLIC, anon, authenticated;
