CREATE TABLE public.workspace_website_intake (
  organization_id varchar(64) PRIMARY KEY REFERENCES public.organizations(id),
  token_digest varchar(64) NOT NULL,
  consent_text text NOT NULL,
  version integer NOT NULL,
  enabled boolean NOT NULL
);
ALTER TABLE public.workspace_website_intake ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.workspace_website_intake FORCE ROW LEVEL SECURITY;
CREATE POLICY workspace_website_intake_firm ON public.workspace_website_intake
  USING (organization_id = current_setting('counsel.organization_id', true))
  WITH CHECK (organization_id = current_setting('counsel.organization_id', true));
REVOKE ALL ON public.workspace_website_intake FROM PUBLIC, anon, authenticated;

ALTER TABLE public.workspace_enquiries ADD COLUMN website_submission_id varchar(100);
ALTER TABLE public.workspace_enquiries ADD COLUMN website_source_url varchar(2048);
ALTER TABLE public.workspace_enquiries ADD COLUMN website_consent_text text;
ALTER TABLE public.workspace_enquiries ADD UNIQUE (organization_id, website_submission_id);
