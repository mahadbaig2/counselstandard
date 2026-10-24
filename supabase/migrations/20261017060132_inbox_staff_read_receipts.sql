CREATE TABLE IF NOT EXISTS public.conversation_reads (
  conversation_id varchar(36) REFERENCES public.conversations(id) NOT NULL,
  user_id varchar(64) REFERENCES public.users(id) NOT NULL,
  read_at timestamptz NOT NULL,
  PRIMARY KEY (conversation_id, user_id)
);
ALTER TABLE public.conversations ADD COLUMN IF NOT EXISTS intake_data json NOT NULL DEFAULT '{}';
ALTER TABLE public.approved_knowledge ADD COLUMN IF NOT EXISTS review_metadata json NOT NULL DEFAULT '{}';
ALTER TABLE public.conversation_reads ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON public.conversation_reads FROM PUBLIC, anon, authenticated;
CREATE INDEX IF NOT EXISTS ix_inbox_inbound_created ON public.conversation_messages(conversation_id, direction, created_at DESC);
