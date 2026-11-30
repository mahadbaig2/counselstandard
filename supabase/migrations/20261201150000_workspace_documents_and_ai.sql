ALTER TABLE public.workspace_documents
  ADD COLUMN mime_type varchar(100) NOT NULL DEFAULT 'text/plain',
  ADD COLUMN version integer NOT NULL DEFAULT 1,
  ADD COLUMN supersedes_id varchar(36),
  ADD COLUMN scan_status varchar(20) NOT NULL DEFAULT 'pending' CHECK (scan_status IN ('pending', 'clean', 'rejected')),
  ADD FOREIGN KEY (organization_id, supersedes_id) REFERENCES public.workspace_documents(organization_id, id);

ALTER TABLE public.workspace_documents NO FORCE ROW LEVEL SECURITY;
UPDATE public.workspace_documents SET scan_status = 'clean' WHERE lower(filename) LIKE '%.txt';
ALTER TABLE public.workspace_documents FORCE ROW LEVEL SECURITY;

CREATE TABLE public.workspace_document_text (
  id varchar(36) PRIMARY KEY,
  organization_id varchar(64) NOT NULL REFERENCES public.organizations(id),
  document_id varchar(36) NOT NULL,
  source varchar(20) NOT NULL CHECK (source IN ('original', 'ocr')),
  text text NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (organization_id, document_id, source),
  FOREIGN KEY (organization_id, document_id) REFERENCES public.workspace_documents(organization_id, id)
);
ALTER TABLE public.workspace_document_text ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.workspace_document_text FORCE ROW LEVEL SECURITY;
CREATE POLICY workspace_document_text_firm ON public.workspace_document_text
  USING (organization_id = current_setting('counsel.organization_id', true))
  WITH CHECK (organization_id = current_setting('counsel.organization_id', true));
REVOKE ALL ON public.workspace_document_text FROM PUBLIC, anon, authenticated;

CREATE TABLE public.workspace_knowledge_chunks (
  id varchar(36) PRIMARY KEY,
  organization_id varchar(64) NOT NULL REFERENCES public.organizations(id),
  source_type varchar(20) NOT NULL CHECK (source_type IN ('knowledge', 'document')),
  source_id varchar(36) NOT NULL,
  version integer NOT NULL DEFAULT 1,
  chunk_text text NOT NULL,
  access_category varchar(20) NOT NULL DEFAULT 'firm' CHECK (access_category IN ('firm', 'owner')),
  created_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX ix_workspace_chunks_firm ON public.workspace_knowledge_chunks (organization_id, source_type, source_id);
ALTER TABLE public.workspace_knowledge_chunks ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.workspace_knowledge_chunks FORCE ROW LEVEL SECURITY;
CREATE POLICY workspace_knowledge_chunks_firm ON public.workspace_knowledge_chunks
  USING (organization_id = current_setting('counsel.organization_id', true))
  WITH CHECK (organization_id = current_setting('counsel.organization_id', true));
REVOKE ALL ON public.workspace_knowledge_chunks FROM PUBLIC, anon, authenticated;

ALTER TABLE public.workspace_ai_settings
  ADD COLUMN ai_monthly_budget integer NOT NULL DEFAULT 1000;

CREATE TABLE public.workspace_agent_runs (
  id varchar(36) PRIMARY KEY,
  organization_id varchar(64) NOT NULL REFERENCES public.organizations(id),
  actor_id varchar(64) NOT NULL REFERENCES public.users(id),
  kind varchar(40) NOT NULL,
  model varchar(128) NOT NULL,
  input_tokens integer NOT NULL DEFAULT 0,
  output_tokens integer NOT NULL DEFAULT 0,
  cost_estimate integer NOT NULL DEFAULT 0,
  latency_ms integer NOT NULL DEFAULT 0,
  outcome varchar(20) NOT NULL CHECK (outcome IN ('succeeded', 'failed', 'blocked', 'budget_exceeded')),
  error varchar(500),
  created_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX ix_workspace_agent_runs_firm ON public.workspace_agent_runs (organization_id, created_at);
ALTER TABLE public.workspace_agent_runs ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.workspace_agent_runs FORCE ROW LEVEL SECURITY;
CREATE POLICY workspace_agent_runs_firm ON public.workspace_agent_runs
  USING (organization_id = current_setting('counsel.organization_id', true))
  WITH CHECK (organization_id = current_setting('counsel.organization_id', true));
REVOKE ALL ON public.workspace_agent_runs FROM PUBLIC, anon, authenticated;
