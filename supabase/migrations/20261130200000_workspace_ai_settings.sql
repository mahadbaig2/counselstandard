CREATE TABLE public.workspace_ai_settings (
  organization_id varchar(64) PRIMARY KEY REFERENCES public.organizations(id),
  enabled boolean NOT NULL
);
ALTER TABLE public.workspace_ai_settings ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.workspace_ai_settings FORCE ROW LEVEL SECURITY;
CREATE POLICY workspace_ai_settings_firm ON public.workspace_ai_settings
  USING (organization_id = current_setting('counsel.organization_id', true))
  WITH CHECK (organization_id = current_setting('counsel.organization_id', true));
REVOKE ALL ON public.workspace_ai_settings FROM PUBLIC, anon, authenticated;
