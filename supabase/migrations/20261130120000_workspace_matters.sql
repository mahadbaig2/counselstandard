ALTER TABLE public.workspace_enquiries ADD UNIQUE (organization_id, id);

CREATE TABLE public.workspace_matters (
  id varchar(36) PRIMARY KEY,
  organization_id varchar(64) NOT NULL,
  enquiry_id varchar(36) NOT NULL,
  responsible_user_id varchar(64) NOT NULL REFERENCES public.users(id),
  reference varchar(255) NOT NULL,
  evidence_reference varchar(255),
  status varchar(40) NOT NULL CHECK (status IN ('pending_review', 'open', 'closed')),
  created_at timestamptz NOT NULL,
  FOREIGN KEY (organization_id, enquiry_id) REFERENCES public.workspace_enquiries(organization_id, id),
  UNIQUE (organization_id, enquiry_id),
  UNIQUE (organization_id, reference)
);

ALTER TABLE public.workspace_matters ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.workspace_matters FORCE ROW LEVEL SECURITY;
CREATE POLICY workspace_matters_firm ON public.workspace_matters
  USING (organization_id = current_setting('counsel.organization_id', true))
  WITH CHECK (organization_id = current_setting('counsel.organization_id', true));
REVOKE ALL ON public.workspace_matters FROM PUBLIC, anon, authenticated;
