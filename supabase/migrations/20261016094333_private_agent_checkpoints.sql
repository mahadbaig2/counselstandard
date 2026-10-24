-- LangGraph creates its versioned checkpoint tables here on first activation.
-- This schema is deliberately outside Supabase's exposed public schema.
CREATE SCHEMA IF NOT EXISTS agent_private;
REVOKE ALL ON SCHEMA agent_private FROM PUBLIC, anon, authenticated;
