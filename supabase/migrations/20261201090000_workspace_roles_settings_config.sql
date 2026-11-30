ALTER TABLE public.organizations
  ADD COLUMN country varchar(2),
  ADD COLUMN business_hours jsonb NOT NULL DEFAULT '{}'::jsonb,
  ADD COLUMN default_assignee varchar(64) REFERENCES public.users(id);

CREATE TABLE public.workspace_services (
  id varchar(36) PRIMARY KEY,
  organization_id varchar(64) NOT NULL REFERENCES public.organizations(id),
  code varchar(64) NOT NULL,
  name varchar(255) NOT NULL,
  active boolean NOT NULL DEFAULT true,
  version integer NOT NULL DEFAULT 1,
  created_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (organization_id, id),
  UNIQUE (organization_id, code)
);
CREATE INDEX ix_workspace_services_firm ON public.workspace_services (organization_id, code);
ALTER TABLE public.workspace_services ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.workspace_services FORCE ROW LEVEL SECURITY;
CREATE POLICY workspace_services_firm ON public.workspace_services
  USING (organization_id = current_setting('counsel.organization_id', true))
  WITH CHECK (organization_id = current_setting('counsel.organization_id', true));
REVOKE ALL ON public.workspace_services FROM PUBLIC, anon, authenticated;

CREATE TABLE public.workspace_templates (
  id varchar(36) PRIMARY KEY,
  organization_id varchar(64) NOT NULL REFERENCES public.organizations(id),
  name varchar(255) NOT NULL,
  channel varchar(20) NOT NULL CHECK (channel IN ('whatsapp', 'email', 'internal')),
  body text NOT NULL,
  meta_template_name varchar(128),
  language varchar(20) NOT NULL DEFAULT 'en',
  version integer NOT NULL DEFAULT 1,
  supersedes_id varchar(36),
  approved_by varchar(64) REFERENCES public.users(id),
  approved_at timestamptz,
  created_by varchar(64) NOT NULL REFERENCES public.users(id),
  created_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (organization_id, id),
  UNIQUE (organization_id, supersedes_id),
  FOREIGN KEY (organization_id, supersedes_id) REFERENCES public.workspace_templates(organization_id, id)
);
CREATE INDEX ix_workspace_templates_firm ON public.workspace_templates (organization_id, name, version);
ALTER TABLE public.workspace_templates ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.workspace_templates FORCE ROW LEVEL SECURITY;
CREATE POLICY workspace_templates_firm ON public.workspace_templates
  USING (organization_id = current_setting('counsel.organization_id', true))
  WITH CHECK (organization_id = current_setting('counsel.organization_id', true));
REVOKE ALL ON public.workspace_templates FROM PUBLIC, anon, authenticated;
