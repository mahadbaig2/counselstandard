CREATE TABLE public.workspace_followup_drafts (
  id varchar(36) PRIMARY KEY,
  organization_id varchar(64) NOT NULL,
  enquiry_id varchar(36) NOT NULL,
  enquiry_version integer NOT NULL,
  body text NOT NULL,
  created_by varchar(64) NOT NULL REFERENCES public.users(id),
  created_at timestamptz NOT NULL,
  expires_at timestamptz NOT NULL,
  reviewed_by varchar(64) REFERENCES public.users(id),
  reviewed_at timestamptz,
  decision varchar(20) NOT NULL CHECK (decision IN ('pending', 'approved', 'rejected')),
  FOREIGN KEY (organization_id, enquiry_id) REFERENCES public.workspace_enquiries(organization_id, id)
);
CREATE INDEX ix_workspace_followup_firm_date ON public.workspace_followup_drafts (organization_id, created_at);
ALTER TABLE public.workspace_followup_drafts ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.workspace_followup_drafts FORCE ROW LEVEL SECURITY;
CREATE POLICY workspace_followup_firm ON public.workspace_followup_drafts
  USING (organization_id = current_setting('counsel.organization_id', true))
  WITH CHECK (organization_id = current_setting('counsel.organization_id', true));
REVOKE ALL ON public.workspace_followup_drafts FROM PUBLIC, anon, authenticated;
