-- Baseline of the existing Counsel Standard CRM schema. CREATE IF NOT EXISTS preserves
-- the established hosted tables and records; it also supports a fresh project.
CREATE TABLE IF NOT EXISTS public.organizations (
  id varchar(64) PRIMARY KEY, name varchar(255) NOT NULL,
  jurisdiction varchar(10) DEFAULT 'PK', currency varchar(10) DEFAULT 'PKR',
  is_test boolean DEFAULT false, created_at timestamptz DEFAULT now()
);
CREATE TABLE IF NOT EXISTS public.roles (
  id varchar(64) PRIMARY KEY, name varchar(100) NOT NULL, permissions jsonb DEFAULT '[]'::jsonb
);
CREATE TABLE IF NOT EXISTS public.users (
  id varchar(64) PRIMARY KEY, name varchar(255) NOT NULL, email varchar(255) UNIQUE NOT NULL,
  role_id varchar(64) NOT NULL REFERENCES public.roles(id), is_active boolean DEFAULT true,
  is_test boolean DEFAULT false, created_at timestamptz DEFAULT now()
);
CREATE TABLE IF NOT EXISTS public.services (
  id varchar(64) PRIMARY KEY, code varchar(50) UNIQUE NOT NULL, name varchar(255) NOT NULL,
  category varchar(100) DEFAULT 'legal_consultation', standard_fee integer DEFAULT 0,
  currency varchar(10) DEFAULT 'PKR', is_active boolean DEFAULT true, is_test boolean DEFAULT false
);
CREATE TABLE IF NOT EXISTS public.contacts (
  id varchar(36) PRIMARY KEY DEFAULT gen_random_uuid()::text,
  display_id varchar(64) UNIQUE NOT NULL, full_name varchar(255) NOT NULL,
  primary_phone varchar(50), primary_email varchar(255), preferred_language varchar(10) DEFAULT 'en',
  relationship_type varchar(50) DEFAULT 'prospect', is_test boolean DEFAULT true,
  created_at timestamptz DEFAULT now(), updated_at timestamptz DEFAULT now()
);
CREATE TABLE IF NOT EXISTS public.contact_channels (
  id varchar(36) PRIMARY KEY DEFAULT gen_random_uuid()::text,
  contact_id varchar(36) NOT NULL REFERENCES public.contacts(id) ON DELETE CASCADE,
  channel_type varchar(50) NOT NULL, value varchar(255) NOT NULL, is_primary boolean DEFAULT false
);
CREATE TABLE IF NOT EXISTS public.enquiries (
  id varchar(36) PRIMARY KEY DEFAULT gen_random_uuid()::text,
  display_id varchar(64) UNIQUE NOT NULL, contact_id varchar(36) NOT NULL REFERENCES public.contacts(id),
  service_id varchar(64) REFERENCES public.services(id), source_channel varchar(50) DEFAULT 'web_form',
  original_request text NOT NULL, extracted_summary text, confirmed_facts jsonb DEFAULT '{}'::jsonb,
  stage varchar(50) NOT NULL DEFAULT 'new', priority varchar(20) DEFAULT 'medium',
  owner_id varchar(64) REFERENCES public.users(id), next_action varchar(255), next_action_due timestamptz,
  version integer NOT NULL DEFAULT 1, is_test boolean DEFAULT true,
  created_at timestamptz DEFAULT now(), updated_at timestamptz DEFAULT now()
);
CREATE TABLE IF NOT EXISTS public.audit_events (
  id varchar(36) PRIMARY KEY DEFAULT gen_random_uuid()::text,
  actor_id varchar(64) NOT NULL, actor_name varchar(255) NOT NULL, client_surface varchar(50) NOT NULL,
  operation varchar(100) NOT NULL, entity_type varchar(50) NOT NULL, entity_id varchar(64) NOT NULL,
  before_state jsonb, after_state jsonb, correlation_id varchar(64) NOT NULL, timestamp timestamptz DEFAULT now()
);
CREATE TABLE IF NOT EXISTS public.idempotency_records (
  key varchar(128) PRIMARY KEY, operation varchar(100) NOT NULL,
  response_json jsonb NOT NULL, created_at timestamptz DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_contacts_full_name ON public.contacts(full_name);
CREATE INDEX IF NOT EXISTS idx_contacts_primary_email ON public.contacts(primary_email);
CREATE INDEX IF NOT EXISTS idx_contacts_primary_phone ON public.contacts(primary_phone);
CREATE INDEX IF NOT EXISTS idx_contact_channels_value ON public.contact_channels(value);
CREATE INDEX IF NOT EXISTS idx_enquiries_stage ON public.enquiries(stage);
CREATE INDEX IF NOT EXISTS idx_audit_events_entity_id ON public.audit_events(entity_id);
CREATE INDEX IF NOT EXISTS idx_audit_events_timestamp ON public.audit_events(timestamp);
CREATE INDEX IF NOT EXISTS idx_audit_events_correlation_id ON public.audit_events(correlation_id);

-- The browser uses the Railway business API, not Supabase's direct Data API.
-- No anon/authenticated allow-all policies: public API roles cannot read CRM rows.
ALTER TABLE public.organizations ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.roles ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.users ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.services ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.contacts ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.contact_channels ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.enquiries ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.audit_events ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.idempotency_records ENABLE ROW LEVEL SECURITY;
