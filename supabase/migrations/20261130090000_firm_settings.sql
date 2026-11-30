ALTER TABLE public.organizations
  ADD COLUMN timezone varchar(100) NOT NULL DEFAULT 'UTC',
  ADD COLUMN locale varchar(35) NOT NULL DEFAULT 'en',
  ADD COLUMN settings_version integer NOT NULL DEFAULT 1,
  ADD COLUMN suspended_at timestamptz;

CREATE TABLE public.firm_settings_audit (
  id varchar(36) PRIMARY KEY,
  organization_id varchar(64) NOT NULL REFERENCES public.organizations(id),
  actor_id varchar(64) NOT NULL,
  before_state jsonb NOT NULL,
  after_state jsonb NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX ix_firm_settings_audit_organization_id ON public.firm_settings_audit(organization_id);
ALTER TABLE public.firm_settings_audit ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON public.firm_settings_audit FROM PUBLIC, anon, authenticated;
