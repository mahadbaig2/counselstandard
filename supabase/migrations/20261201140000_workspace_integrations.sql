CREATE TABLE public.workspace_task_links (
  id varchar(36) PRIMARY KEY,
  organization_id varchar(64) NOT NULL REFERENCES public.organizations(id),
  enquiry_id varchar(36),
  matter_id varchar(36),
  connection_id varchar(36) NOT NULL,
  grant_id varchar(36) NOT NULL,
  external_id varchar(255) NOT NULL,
  permalink_url varchar(2048),
  status varchar(20) NOT NULL DEFAULT 'pending' CHECK (status IN ('pending', 'linked', 'quarantined', 'failed')),
  idempotency_key varchar(255) NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (organization_id, idempotency_key),
  FOREIGN KEY (organization_id, enquiry_id) REFERENCES public.workspace_enquiries(organization_id, id),
  FOREIGN KEY (organization_id, matter_id) REFERENCES public.workspace_matters(organization_id, id),
  FOREIGN KEY (organization_id, connection_id) REFERENCES public.workspace_provider_connections(organization_id, id),
  FOREIGN KEY (organization_id, grant_id) REFERENCES public.workspace_resource_grants(organization_id, id)
);
CREATE INDEX ix_workspace_task_links_firm ON public.workspace_task_links (organization_id, created_at);
ALTER TABLE public.workspace_task_links ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.workspace_task_links FORCE ROW LEVEL SECURITY;
CREATE POLICY workspace_task_links_firm ON public.workspace_task_links
  USING (organization_id = current_setting('counsel.organization_id', true))
  WITH CHECK (organization_id = current_setting('counsel.organization_id', true));
REVOKE ALL ON public.workspace_task_links FROM PUBLIC, anon, authenticated;

CREATE TABLE public.workspace_document_filings (
  id varchar(36) PRIMARY KEY,
  organization_id varchar(64) NOT NULL REFERENCES public.organizations(id),
  document_id varchar(36) NOT NULL,
  connection_id varchar(36) NOT NULL,
  grant_id varchar(36) NOT NULL,
  external_reference varchar(500),
  sha256 varchar(64) NOT NULL,
  version integer NOT NULL DEFAULT 1,
  filing_state varchar(20) NOT NULL DEFAULT 'pending' CHECK (filing_state IN ('pending', 'filed', 'quarantined', 'failed')),
  last_error text,
  created_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (organization_id, document_id, grant_id),
  FOREIGN KEY (organization_id, document_id) REFERENCES public.workspace_documents(organization_id, id),
  FOREIGN KEY (organization_id, connection_id) REFERENCES public.workspace_provider_connections(organization_id, id),
  FOREIGN KEY (organization_id, grant_id) REFERENCES public.workspace_resource_grants(organization_id, id)
);
CREATE INDEX ix_workspace_doc_filings_firm ON public.workspace_document_filings (organization_id, created_at);
ALTER TABLE public.workspace_document_filings ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.workspace_document_filings FORCE ROW LEVEL SECURITY;
CREATE POLICY workspace_doc_filings_firm ON public.workspace_document_filings
  USING (organization_id = current_setting('counsel.organization_id', true))
  WITH CHECK (organization_id = current_setting('counsel.organization_id', true));
REVOKE ALL ON public.workspace_document_filings FROM PUBLIC, anon, authenticated;
