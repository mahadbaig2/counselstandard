CREATE TABLE public.workspace_knowledge (
  id varchar(36) PRIMARY KEY,
  organization_id varchar(64) NOT NULL REFERENCES public.organizations(id),
  title varchar(255) NOT NULL,
  category varchar(40) NOT NULL,
  source_reference varchar(255) NOT NULL,
  body text NOT NULL,
  version integer NOT NULL,
  supersedes_id varchar(36),
  created_by varchar(64) NOT NULL REFERENCES public.users(id),
  reviewed_by varchar(64) REFERENCES public.users(id),
  effective_on date,
  review_due_on date,
  state varchar(20) NOT NULL CHECK (state IN ('draft', 'approved', 'superseded')),
  UNIQUE (organization_id, id),
  UNIQUE (organization_id, supersedes_id),
  FOREIGN KEY (organization_id, supersedes_id) REFERENCES public.workspace_knowledge(organization_id, id)
);
CREATE INDEX ix_workspace_knowledge_firm_state ON public.workspace_knowledge (organization_id, state);
ALTER TABLE public.workspace_knowledge ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.workspace_knowledge FORCE ROW LEVEL SECURITY;
CREATE POLICY workspace_knowledge_firm ON public.workspace_knowledge
  USING (organization_id = current_setting('counsel.organization_id', true))
  WITH CHECK (organization_id = current_setting('counsel.organization_id', true));
REVOKE ALL ON public.workspace_knowledge FROM PUBLIC, anon, authenticated;
