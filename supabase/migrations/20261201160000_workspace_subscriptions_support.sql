CREATE TABLE public.workspace_subscriptions (
  organization_id varchar(64) PRIMARY KEY REFERENCES public.organizations(id),
  plan varchar(20) NOT NULL DEFAULT 'trial' CHECK (plan IN ('pilot', 'trial')),
  status varchar(20) NOT NULL DEFAULT 'active' CHECK (status IN ('active', 'past_due', 'suspended')),
  seats integer NOT NULL DEFAULT 10,
  whatsapp_numbers integer NOT NULL DEFAULT 1,
  ai_monthly_budget integer NOT NULL DEFAULT 1000,
  period_start timestamptz,
  period_end timestamptz,
  invoice_reference varchar(128),
  managed_by varchar(128),
  updated_at timestamptz NOT NULL DEFAULT now()
);
ALTER TABLE public.workspace_subscriptions ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.workspace_subscriptions FORCE ROW LEVEL SECURITY;
CREATE POLICY workspace_subscriptions_firm ON public.workspace_subscriptions
  USING (organization_id = current_setting('counsel.organization_id', true))
  WITH CHECK (organization_id = current_setting('counsel.organization_id', true));
REVOKE ALL ON public.workspace_subscriptions FROM PUBLIC, anon, authenticated;

CREATE TABLE public.workspace_support_grants (
  id varchar(36) PRIMARY KEY,
  organization_id varchar(64) NOT NULL REFERENCES public.organizations(id),
  granted_by varchar(64) NOT NULL REFERENCES public.users(id),
  support_user_id varchar(128) NOT NULL,
  scope varchar(20) NOT NULL CHECK (scope IN ('metadata', 'content')),
  expires_at timestamptz NOT NULL,
  revoked_at timestamptz,
  created_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX ix_workspace_support_grants_firm ON public.workspace_support_grants (organization_id, created_at);
ALTER TABLE public.workspace_support_grants ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.workspace_support_grants FORCE ROW LEVEL SECURITY;
CREATE POLICY workspace_support_grants_firm ON public.workspace_support_grants
  USING (organization_id = current_setting('counsel.organization_id', true))
  WITH CHECK (organization_id = current_setting('counsel.organization_id', true));
REVOKE ALL ON public.workspace_support_grants FROM PUBLIC, anon, authenticated;
