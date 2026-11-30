CREATE TABLE public.workspace_exports (
  id varchar(36) PRIMARY KEY,
  organization_id varchar(64) NOT NULL REFERENCES public.organizations(id),
  requested_by varchar(64) NOT NULL REFERENCES public.users(id),
  status varchar(20) NOT NULL DEFAULT 'ready' CHECK (status IN ('pending', 'ready', 'failed')),
  payload jsonb NOT NULL,
  expires_at timestamptz NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX ix_workspace_exports_firm ON public.workspace_exports (organization_id, created_at);
ALTER TABLE public.workspace_exports ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.workspace_exports FORCE ROW LEVEL SECURITY;
CREATE POLICY workspace_exports_firm ON public.workspace_exports
  USING (organization_id = current_setting('counsel.organization_id', true))
  WITH CHECK (organization_id = current_setting('counsel.organization_id', true));
REVOKE ALL ON public.workspace_exports FROM PUBLIC, anon, authenticated;

CREATE TABLE public.workspace_closure_requests (
  id varchar(36) PRIMARY KEY,
  organization_id varchar(64) NOT NULL REFERENCES public.organizations(id),
  requested_by varchar(64) NOT NULL REFERENCES public.users(id),
  reason text,
  status varchar(20) NOT NULL DEFAULT 'requested' CHECK (status IN ('requested', 'cancelled', 'completed')),
  created_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX ix_workspace_closure_firm ON public.workspace_closure_requests (organization_id, created_at);
ALTER TABLE public.workspace_closure_requests ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.workspace_closure_requests FORCE ROW LEVEL SECURITY;
CREATE POLICY workspace_closure_firm ON public.workspace_closure_requests
  USING (organization_id = current_setting('counsel.organization_id', true))
  WITH CHECK (organization_id = current_setting('counsel.organization_id', true));
REVOKE ALL ON public.workspace_closure_requests FROM PUBLIC, anon, authenticated;
