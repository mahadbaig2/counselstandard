-- Provider intake state is private to the Railway business API. No direct
-- Supabase Data API role receives access to provider payloads or links.
ALTER TABLE public.enquiries ADD COLUMN IF NOT EXISTS disposition varchar(30);
ALTER TABLE public.enquiries ADD COLUMN IF NOT EXISTS closure_reason text;
ALTER TABLE public.enquiries ADD COLUMN IF NOT EXISTS qualification_summary text;
ALTER TABLE public.enquiries ADD COLUMN IF NOT EXISTS meeting_at timestamptz;
ALTER TABLE public.enquiries ADD COLUMN IF NOT EXISTS meeting_outcome text;
ALTER TABLE public.enquiries ADD COLUMN IF NOT EXISTS management_decision text;
ALTER TABLE public.enquiries ADD COLUMN IF NOT EXISTS decision_outcome varchar(20);
ALTER TABLE public.enquiries ADD COLUMN IF NOT EXISTS first_contact_at timestamptz;
ALTER TABLE public.enquiries ADD COLUMN IF NOT EXISTS qualified_at timestamptz;
ALTER TABLE public.enquiries ADD COLUMN IF NOT EXISTS meeting_completed_at timestamptz;
ALTER TABLE public.enquiries ADD COLUMN IF NOT EXISTS closed_at timestamptz;

CREATE TABLE IF NOT EXISTS public.provider_events (
  id varchar(36) PRIMARY KEY DEFAULT gen_random_uuid()::text,
  provider varchar(30) NOT NULL,
  event_key varchar(160) NOT NULL,
  resource_id varchar(100) NOT NULL,
  project_id varchar(100),
  payload jsonb NOT NULL,
  state varchar(24) NOT NULL DEFAULT 'pending',
  attempts integer NOT NULL DEFAULT 0,
  claimed_at timestamptz,
  next_attempt_at timestamptz,
  last_error varchar(500),
  created_at timestamptz NOT NULL DEFAULT now(),
  processed_at timestamptz,
  CONSTRAINT uq_provider_event_key UNIQUE (provider, event_key)
);

CREATE TABLE IF NOT EXISTS public.provider_links (
  id varchar(36) PRIMARY KEY DEFAULT gen_random_uuid()::text,
  enquiry_id varchar(36) NOT NULL REFERENCES public.enquiries(id),
  provider varchar(30) NOT NULL,
  resource_type varchar(30) NOT NULL,
  external_id varchar(150) NOT NULL,
  web_url text,
  snapshot jsonb NOT NULL DEFAULT '{}'::jsonb,
  sync_state varchar(24) NOT NULL DEFAULT 'pending',
  last_error varchar(500),
  last_synced_at timestamptz,
  created_at timestamptz NOT NULL DEFAULT now(),
  CONSTRAINT uq_provider_external_id UNIQUE (provider, resource_type, external_id),
  CONSTRAINT uq_enquiry_provider_resource UNIQUE (enquiry_id, provider, resource_type)
);

CREATE TABLE IF NOT EXISTS public.provider_jobs (
  id varchar(36) PRIMARY KEY DEFAULT gen_random_uuid()::text,
  job_key varchar(160) NOT NULL,
  provider varchar(30) NOT NULL,
  operation varchar(50) NOT NULL,
  enquiry_id varchar(36) NOT NULL REFERENCES public.enquiries(id),
  payload jsonb NOT NULL DEFAULT '{}'::jsonb,
  state varchar(24) NOT NULL DEFAULT 'pending',
  attempts integer NOT NULL DEFAULT 0,
  claimed_at timestamptz,
  next_attempt_at timestamptz,
  last_error varchar(500),
  created_at timestamptz NOT NULL DEFAULT now(),
  completed_at timestamptz,
  CONSTRAINT uq_provider_job_key UNIQUE (job_key)
);

CREATE TABLE IF NOT EXISTS public.provider_webhooks (
  provider varchar(30) NOT NULL,
  project_id varchar(100) NOT NULL,
  secret varchar(255) NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (provider, project_id)
);

CREATE TABLE IF NOT EXISTS public.enquiry_documents (
  id varchar(36) PRIMARY KEY DEFAULT gen_random_uuid()::text,
  enquiry_id varchar(36) NOT NULL REFERENCES public.enquiries(id),
  source_provider varchar(30) NOT NULL,
  source_id varchar(150) NOT NULL,
  file_name varchar(255) NOT NULL,
  sha256 varchar(64),
  sharepoint_drive_id varchar(200),
  sharepoint_item_id varchar(200),
  sharepoint_web_url text,
  state varchar(24) NOT NULL DEFAULT 'received',
  last_error varchar(500),
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  CONSTRAINT uq_document_source UNIQUE (source_provider, source_id)
);

CREATE TABLE IF NOT EXISTS public.contact_attempts (
  id varchar(36) PRIMARY KEY DEFAULT gen_random_uuid()::text,
  enquiry_id varchar(36) NOT NULL REFERENCES public.enquiries(id),
  actor_id varchar(64) NOT NULL REFERENCES public.users(id),
  channel varchar(30) NOT NULL,
  outcome varchar(30) NOT NULL,
  note text,
  happened_at timestamptz NOT NULL DEFAULT now(),
  created_at timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_provider_events_due ON public.provider_events(state, next_attempt_at, created_at);
CREATE INDEX IF NOT EXISTS idx_provider_jobs_due ON public.provider_jobs(state, next_attempt_at, created_at);
CREATE INDEX IF NOT EXISTS idx_provider_links_enquiry ON public.provider_links(enquiry_id);
CREATE INDEX IF NOT EXISTS idx_provider_jobs_enquiry ON public.provider_jobs(enquiry_id);
CREATE INDEX IF NOT EXISTS idx_enquiry_documents_enquiry ON public.enquiry_documents(enquiry_id);
CREATE INDEX IF NOT EXISTS idx_contact_attempts_enquiry ON public.contact_attempts(enquiry_id, happened_at DESC);

ALTER TABLE public.provider_events ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.provider_links ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.provider_jobs ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.provider_webhooks ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.enquiry_documents ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.contact_attempts ENABLE ROW LEVEL SECURITY;

REVOKE ALL ON TABLE public.provider_events, public.provider_links, public.provider_jobs,
  public.provider_webhooks, public.enquiry_documents, public.contact_attempts FROM PUBLIC, anon, authenticated;
