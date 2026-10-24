CREATE TABLE IF NOT EXISTS public.approved_knowledge (
  id varchar(36) PRIMARY KEY DEFAULT gen_random_uuid()::text,
  title varchar(255) NOT NULL,
  source_path varchar(1024) NOT NULL,
  content text NOT NULL,
  content_sha256 varchar(64) NOT NULL,
  state varchar(24) NOT NULL DEFAULT 'draft',
  approved_by varchar(64) REFERENCES public.users(id),
  approved_at timestamptz,
  synced_at timestamptz NOT NULL DEFAULT now(),
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  CONSTRAINT uq_approved_knowledge_path UNIQUE (source_path),
  CONSTRAINT ck_approved_knowledge_state CHECK (state IN ('draft','approved','retired'))
);
CREATE INDEX IF NOT EXISTS idx_approved_knowledge_state ON public.approved_knowledge(state);
ALTER TABLE public.approved_knowledge ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON TABLE public.approved_knowledge FROM PUBLIC, anon, authenticated;
