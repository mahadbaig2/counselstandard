ALTER TABLE public.workspace_matters ADD UNIQUE (organization_id, id);
CREATE TABLE public.workspace_documents (
  id varchar(36) PRIMARY KEY,
  organization_id varchar(64) NOT NULL REFERENCES public.organizations(id),
  filename varchar(255) NOT NULL,
  original bytea NOT NULL,
  sha256 varchar(64) NOT NULL,
  uploaded_by varchar(64) NOT NULL REFERENCES public.users(id),
  created_at timestamptz NOT NULL,
  access_category varchar(20) NOT NULL CHECK (access_category IN ('firm', 'owner')),
  contact_id varchar(36),
  enquiry_id varchar(36),
  matter_id varchar(36),
  CHECK (num_nonnulls(contact_id, enquiry_id, matter_id) <= 1),
  FOREIGN KEY (organization_id, contact_id) REFERENCES public.workspace_contacts(organization_id, id),
  FOREIGN KEY (organization_id, enquiry_id) REFERENCES public.workspace_enquiries(organization_id, id),
  FOREIGN KEY (organization_id, matter_id) REFERENCES public.workspace_matters(organization_id, id)
);
CREATE INDEX ix_workspace_documents_firm_date ON public.workspace_documents (organization_id, created_at);
ALTER TABLE public.workspace_documents ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.workspace_documents FORCE ROW LEVEL SECURITY;
CREATE POLICY workspace_documents_firm ON public.workspace_documents
  USING (organization_id = current_setting('counsel.organization_id', true))
  WITH CHECK (organization_id = current_setting('counsel.organization_id', true));
REVOKE ALL ON public.workspace_documents FROM PUBLIC, anon, authenticated;
