-- Backend-only vector corpus; no browser or anonymous data API access.
CREATE EXTENSION IF NOT EXISTS vector WITH SCHEMA extensions;
CREATE SCHEMA IF NOT EXISTS knowledge_private;
REVOKE ALL ON SCHEMA knowledge_private FROM PUBLIC, anon, authenticated;
CREATE TABLE IF NOT EXISTS knowledge_private.chunks (
 id text PRIMARY KEY,
 source_id varchar(36) NOT NULL REFERENCES public.approved_knowledge(id) ON DELETE CASCADE,
 content_sha256 varchar(64) NOT NULL,
 ordinal integer NOT NULL,
 content text NOT NULL,
 embedding extensions.vector(1536) NOT NULL,
 model text NOT NULL,
 is_mock boolean NOT NULL DEFAULT false,
 created_at timestamptz NOT NULL DEFAULT now(),
 UNIQUE(source_id, ordinal)
);
ALTER TABLE knowledge_private.chunks ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON TABLE knowledge_private.chunks FROM PUBLIC, anon, authenticated;
CREATE INDEX IF NOT EXISTS knowledge_chunks_source ON knowledge_private.chunks(source_id);
CREATE INDEX IF NOT EXISTS knowledge_chunks_embedding ON knowledge_private.chunks USING hnsw (embedding extensions.vector_cosine_ops);
CREATE INDEX IF NOT EXISTS conversation_messages_timeline ON public.conversation_messages(conversation_id, created_at DESC);
CREATE INDEX IF NOT EXISTS conversations_updated ON public.conversations(updated_at DESC);
