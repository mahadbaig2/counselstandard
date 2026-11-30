CREATE TABLE public.workspace_whatsapp_routing (
  phone_number_id varchar(100) PRIMARY KEY,
  organization_id varchar(64) NOT NULL REFERENCES public.organizations(id),
  connection_id varchar(36) NOT NULL,
  waba_id varchar(100) NOT NULL,
  active boolean NOT NULL DEFAULT true,
  updated_at timestamptz NOT NULL DEFAULT now()
);
REVOKE ALL ON public.workspace_whatsapp_routing FROM PUBLIC, anon, authenticated;

CREATE TABLE public.workspace_conversations (
  id varchar(36) PRIMARY KEY,
  organization_id varchar(64) NOT NULL REFERENCES public.organizations(id),
  connection_id varchar(36) NOT NULL,
  contact_id varchar(36) NOT NULL,
  enquiry_id varchar(36),
  wa_id varchar(64) NOT NULL,
  assigned_user_id varchar(64) REFERENCES public.users(id),
  human_takeover boolean NOT NULL DEFAULT false,
  contact_match varchar(20) NOT NULL DEFAULT 'matched' CHECK (contact_match IN ('matched', 'created', 'ambiguous')),
  last_inbound_at timestamptz,
  unread_count integer NOT NULL DEFAULT 0,
  version integer NOT NULL DEFAULT 1,
  created_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (organization_id, id),
  UNIQUE (organization_id, connection_id, wa_id),
  FOREIGN KEY (organization_id, connection_id) REFERENCES public.workspace_provider_connections(organization_id, id),
  FOREIGN KEY (organization_id, contact_id) REFERENCES public.workspace_contacts(organization_id, id),
  FOREIGN KEY (organization_id, enquiry_id) REFERENCES public.workspace_enquiries(organization_id, id)
);
CREATE INDEX ix_workspace_conversations_firm ON public.workspace_conversations (organization_id, created_at);
ALTER TABLE public.workspace_conversations ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.workspace_conversations FORCE ROW LEVEL SECURITY;
CREATE POLICY workspace_conversations_firm ON public.workspace_conversations
  USING (organization_id = current_setting('counsel.organization_id', true))
  WITH CHECK (organization_id = current_setting('counsel.organization_id', true));
REVOKE ALL ON public.workspace_conversations FROM PUBLIC, anon, authenticated;

CREATE TABLE public.workspace_messages (
  id varchar(36) PRIMARY KEY,
  organization_id varchar(64) NOT NULL,
  conversation_id varchar(36) NOT NULL,
  direction varchar(10) NOT NULL CHECK (direction IN ('inbound', 'outbound')),
  body text,
  media jsonb,
  provider_message_id varchar(255),
  status varchar(20) NOT NULL DEFAULT 'queued' CHECK (status IN ('queued', 'sent', 'delivered', 'read', 'failed', 'unknown')),
  author_id varchar(64) REFERENCES public.users(id),
  template_name varchar(128),
  idempotency_key varchar(255),
  error text,
  created_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (organization_id, provider_message_id),
  UNIQUE (organization_id, idempotency_key),
  FOREIGN KEY (organization_id, conversation_id) REFERENCES public.workspace_conversations(organization_id, id)
);
CREATE INDEX ix_workspace_messages_conv ON public.workspace_messages (organization_id, conversation_id, created_at);
ALTER TABLE public.workspace_messages ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.workspace_messages FORCE ROW LEVEL SECURITY;
CREATE POLICY workspace_messages_firm ON public.workspace_messages
  USING (organization_id = current_setting('counsel.organization_id', true))
  WITH CHECK (organization_id = current_setting('counsel.organization_id', true));
REVOKE ALL ON public.workspace_messages FROM PUBLIC, anon, authenticated;

CREATE TABLE public.workspace_conversation_notes (
  id varchar(36) PRIMARY KEY,
  organization_id varchar(64) NOT NULL,
  conversation_id varchar(36) NOT NULL,
  author_id varchar(64) NOT NULL REFERENCES public.users(id),
  body text NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now(),
  FOREIGN KEY (organization_id, conversation_id) REFERENCES public.workspace_conversations(organization_id, id)
);
CREATE INDEX ix_workspace_conv_notes_conv ON public.workspace_conversation_notes (organization_id, conversation_id, created_at);
ALTER TABLE public.workspace_conversation_notes ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.workspace_conversation_notes FORCE ROW LEVEL SECURITY;
CREATE POLICY workspace_conv_notes_firm ON public.workspace_conversation_notes
  USING (organization_id = current_setting('counsel.organization_id', true))
  WITH CHECK (organization_id = current_setting('counsel.organization_id', true));
REVOKE ALL ON public.workspace_conversation_notes FROM PUBLIC, anon, authenticated;

ALTER TABLE public.organizations
  ADD COLUMN auto_ack_enabled boolean NOT NULL DEFAULT false,
  ADD COLUMN auto_ack_template_id varchar(36),
  ADD FOREIGN KEY (id, auto_ack_template_id) REFERENCES public.workspace_templates(organization_id, id);
