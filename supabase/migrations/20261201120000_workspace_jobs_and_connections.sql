CREATE TABLE public.workspace_provider_connections (
  id varchar(36) PRIMARY KEY,
  organization_id varchar(64) NOT NULL REFERENCES public.organizations(id),
  provider varchar(40) NOT NULL CHECK (provider IN ('meta_whatsapp', 'composio_asana', 'composio_sharepoint', 'email')),
  status varchar(30) NOT NULL DEFAULT 'not_started' CHECK (status IN ('not_started', 'authorization_pending', 'verifying', 'connected', 'degraded', 'disconnected')),
  external_account_id varchar(255),
  encrypted_credentials bytea,
  scopes jsonb NOT NULL DEFAULT '[]'::jsonb,
  expires_at timestamptz,
  last_verified_at timestamptz,
  last_error text,
  version integer NOT NULL DEFAULT 1,
  created_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (organization_id, id),
  UNIQUE (organization_id, provider, external_account_id)
);
CREATE UNIQUE INDEX uq_meta_whatsapp_phone_global
  ON public.workspace_provider_connections (provider, external_account_id)
  WHERE provider = 'meta_whatsapp' AND external_account_id IS NOT NULL AND status <> 'disconnected';
CREATE INDEX ix_workspace_connections_firm ON public.workspace_provider_connections (organization_id, provider);
ALTER TABLE public.workspace_provider_connections ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.workspace_provider_connections FORCE ROW LEVEL SECURITY;
CREATE POLICY workspace_provider_connections_firm ON public.workspace_provider_connections
  USING (organization_id = current_setting('counsel.organization_id', true))
  WITH CHECK (organization_id = current_setting('counsel.organization_id', true));
REVOKE ALL ON public.workspace_provider_connections FROM PUBLIC, anon, authenticated;

CREATE TABLE public.workspace_resource_grants (
  id varchar(36) PRIMARY KEY,
  organization_id varchar(64) NOT NULL,
  connection_id varchar(36) NOT NULL,
  resource_type varchar(40) NOT NULL,
  external_id varchar(255) NOT NULL,
  display_name varchar(255) NOT NULL,
  capabilities jsonb NOT NULL DEFAULT '[]'::jsonb,
  revoked_at timestamptz,
  created_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (organization_id, id),
  UNIQUE (organization_id, connection_id, resource_type, external_id),
  FOREIGN KEY (organization_id, connection_id) REFERENCES public.workspace_provider_connections(organization_id, id)
);
CREATE INDEX ix_workspace_grants_conn ON public.workspace_resource_grants (organization_id, connection_id);
ALTER TABLE public.workspace_resource_grants ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.workspace_resource_grants FORCE ROW LEVEL SECURITY;
CREATE POLICY workspace_resource_grants_firm ON public.workspace_resource_grants
  USING (organization_id = current_setting('counsel.organization_id', true))
  WITH CHECK (organization_id = current_setting('counsel.organization_id', true));
REVOKE ALL ON public.workspace_resource_grants FROM PUBLIC, anon, authenticated;

CREATE TABLE public.workspace_provider_events (
  id varchar(36) PRIMARY KEY,
  organization_id varchar(64) NOT NULL REFERENCES public.organizations(id),
  provider varchar(40) NOT NULL,
  event_key varchar(255) NOT NULL,
  payload jsonb NOT NULL,
  state varchar(20) NOT NULL DEFAULT 'received' CHECK (state IN ('received', 'processed', 'ignored', 'failed')),
  received_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (provider, event_key)
);
CREATE INDEX ix_workspace_events_firm ON public.workspace_provider_events (organization_id, received_at);
ALTER TABLE public.workspace_provider_events ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.workspace_provider_events FORCE ROW LEVEL SECURITY;
CREATE POLICY workspace_provider_events_firm ON public.workspace_provider_events
  USING (organization_id = current_setting('counsel.organization_id', true))
  WITH CHECK (organization_id = current_setting('counsel.organization_id', true));
REVOKE ALL ON public.workspace_provider_events FROM PUBLIC, anon, authenticated;

CREATE TABLE public.workspace_jobs (
  id varchar(36) PRIMARY KEY,
  organization_id varchar(64) NOT NULL REFERENCES public.organizations(id),
  kind varchar(60) NOT NULL,
  payload jsonb NOT NULL,
  idempotency_key varchar(255) NOT NULL,
  state varchar(20) NOT NULL DEFAULT 'pending' CHECK (state IN ('pending', 'running', 'succeeded', 'failed', 'dead', 'unknown', 'blocked')),
  attempts integer NOT NULL DEFAULT 0,
  max_attempts integer NOT NULL DEFAULT 5,
  next_attempt_at timestamptz NOT NULL DEFAULT now(),
  last_error text,
  connection_id varchar(36),
  grant_id varchar(36),
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (organization_id, idempotency_key),
  FOREIGN KEY (organization_id, connection_id) REFERENCES public.workspace_provider_connections(organization_id, id),
  FOREIGN KEY (organization_id, grant_id) REFERENCES public.workspace_resource_grants(organization_id, id)
);
CREATE INDEX ix_workspace_jobs_org_state ON public.workspace_jobs (organization_id, state, next_attempt_at);
ALTER TABLE public.workspace_jobs ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.workspace_jobs FORCE ROW LEVEL SECURITY;
CREATE POLICY workspace_jobs_firm ON public.workspace_jobs
  USING (organization_id = current_setting('counsel.organization_id', true))
  WITH CHECK (organization_id = current_setting('counsel.organization_id', true));
REVOKE ALL ON public.workspace_jobs FROM PUBLIC, anon, authenticated;

ALTER TABLE public.workspace_alerts
  ALTER COLUMN enquiry_id DROP NOT NULL,
  ADD COLUMN detail varchar(500),
  DROP CONSTRAINT IF EXISTS workspace_alerts_kind_check,
  ADD CONSTRAINT workspace_alerts_kind_check CHECK (kind IN ('website_received', 'enquiry_assigned', 'intake_failed'));

ALTER TABLE public.firm_memberships
  ADD COLUMN email_notifications boolean NOT NULL DEFAULT false,
  ADD COLUMN notification_email varchar(255);
