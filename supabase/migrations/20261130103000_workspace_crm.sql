CREATE TABLE public.workspace_contacts (
  id varchar(36) PRIMARY KEY,
  organization_id varchar(64) NOT NULL REFERENCES public.organizations(id),
  full_name varchar(255) NOT NULL,
  email varchar(255),
  phone varchar(50),
  created_at timestamptz NOT NULL,
  UNIQUE (organization_id, id)
);

CREATE TABLE public.workspace_enquiries (
  id varchar(36) PRIMARY KEY,
  organization_id varchar(64) NOT NULL REFERENCES public.organizations(id),
  contact_id varchar(36) NOT NULL,
  original_request text NOT NULL,
  source_channel varchar(50) NOT NULL,
  stage varchar(40) NOT NULL,
  next_action varchar(255),
  version integer NOT NULL,
  request_key varchar(128) NOT NULL,
  request_hash varchar(64) NOT NULL,
  created_at timestamptz NOT NULL,
  FOREIGN KEY (organization_id, contact_id) REFERENCES public.workspace_contacts(organization_id, id),
  UNIQUE (organization_id, request_key)
);
CREATE INDEX ix_workspace_enquiries_firm_created ON public.workspace_enquiries(organization_id, created_at);

CREATE TABLE public.workspace_crm_audit (
  id varchar(36) PRIMARY KEY,
  organization_id varchar(64) NOT NULL REFERENCES public.organizations(id),
  entity_id varchar(36) NOT NULL,
  actor_id varchar(64) NOT NULL REFERENCES public.users(id),
  action varchar(50) NOT NULL,
  changes jsonb NOT NULL,
  created_at timestamptz NOT NULL
);
CREATE INDEX ix_workspace_crm_audit_organization_id ON public.workspace_crm_audit(organization_id);

ALTER TABLE public.workspace_contacts ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.workspace_contacts FORCE ROW LEVEL SECURITY;
CREATE POLICY workspace_contacts_firm ON public.workspace_contacts
  USING (organization_id = current_setting('counsel.organization_id', true))
  WITH CHECK (organization_id = current_setting('counsel.organization_id', true));
ALTER TABLE public.workspace_enquiries ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.workspace_enquiries FORCE ROW LEVEL SECURITY;
CREATE POLICY workspace_enquiries_firm ON public.workspace_enquiries
  USING (organization_id = current_setting('counsel.organization_id', true))
  WITH CHECK (organization_id = current_setting('counsel.organization_id', true));
ALTER TABLE public.workspace_crm_audit ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.workspace_crm_audit FORCE ROW LEVEL SECURITY;
CREATE POLICY workspace_audit_read ON public.workspace_crm_audit FOR SELECT
  USING (organization_id = current_setting('counsel.organization_id', true));
CREATE POLICY workspace_audit_insert ON public.workspace_crm_audit FOR INSERT
  WITH CHECK (organization_id = current_setting('counsel.organization_id', true));

REVOKE ALL ON public.workspace_contacts, public.workspace_enquiries, public.workspace_crm_audit
  FROM PUBLIC, anon, authenticated;
