-- Private CRM-owned conversation and agent control state. Apply before enabling agents.
CREATE TABLE IF NOT EXISTS public.conversations (
  id varchar(36) PRIMARY KEY DEFAULT gen_random_uuid()::text,
  contact_id varchar(36) REFERENCES public.contacts(id),
  enquiry_id varchar(36) REFERENCES public.enquiries(id),
  phone_number_id varchar(100) NOT NULL,
  wa_id varchar(50) NOT NULL,
  status varchar(24) NOT NULL DEFAULT 'open',
  assigned_user_id varchar(64) REFERENCES public.users(id),
  is_test boolean NOT NULL DEFAULT true,
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  CONSTRAINT uq_conversation_whatsapp_identity UNIQUE (phone_number_id, wa_id)
);

CREATE TABLE IF NOT EXISTS public.conversation_messages (
  id varchar(36) PRIMARY KEY DEFAULT gen_random_uuid()::text,
  conversation_id varchar(36) NOT NULL REFERENCES public.conversations(id),
  provider_message_id varchar(160),
  direction varchar(12) NOT NULL,
  kind varchar(24) NOT NULL DEFAULT 'text',
  body text,
  state varchar(24) NOT NULL DEFAULT 'received',
  actor_id varchar(64),
  created_at timestamptz NOT NULL DEFAULT now(),
  sent_at timestamptz,
  CONSTRAINT uq_conversation_provider_message UNIQUE (provider_message_id)
);

CREATE TABLE IF NOT EXISTS public.agent_runs (
  id varchar(36) PRIMARY KEY DEFAULT gen_random_uuid()::text,
  source_event_id varchar(36) NOT NULL REFERENCES public.provider_events(id),
  conversation_id varchar(36) NOT NULL REFERENCES public.conversations(id),
  enquiry_id varchar(36) REFERENCES public.enquiries(id),
  specialist varchar(32) NOT NULL,
  state varchar(24) NOT NULL DEFAULT 'pending',
  summary text,
  last_error varchar(500),
  created_at timestamptz NOT NULL DEFAULT now(),
  completed_at timestamptz,
  CONSTRAINT uq_agent_run_source_event UNIQUE (source_event_id)
);

CREATE TABLE IF NOT EXISTS public.agent_approvals (
  id varchar(36) PRIMARY KEY DEFAULT gen_random_uuid()::text,
  run_id varchar(36) NOT NULL REFERENCES public.agent_runs(id),
  conversation_id varchar(36) NOT NULL REFERENCES public.conversations(id),
  kind varchar(32) NOT NULL,
  draft text NOT NULL,
  state varchar(24) NOT NULL DEFAULT 'pending',
  requested_at timestamptz NOT NULL DEFAULT now(),
  decided_by varchar(64) REFERENCES public.users(id),
  decided_at timestamptz,
  decision_note text
);

CREATE INDEX IF NOT EXISTS idx_conversation_messages_timeline ON public.conversation_messages(conversation_id, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_agent_runs_conversation ON public.agent_runs(conversation_id, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_agent_approvals_queue ON public.agent_approvals(state, requested_at);

ALTER TABLE public.conversations ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.conversation_messages ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.agent_runs ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.agent_approvals ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON TABLE public.conversations, public.conversation_messages, public.agent_runs,
  public.agent_approvals FROM PUBLIC, anon, authenticated;
