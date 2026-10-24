-- Repair the first synthetic check, whose pooler ignored a startup search_path.
-- No live client checkpoint data has been written. Existing test tables move
-- with their indexes; fresh databases simply use the private schema later.
DO $$
BEGIN
  IF to_regclass('public.checkpoint_migrations') IS NOT NULL THEN
    ALTER TABLE public.checkpoint_migrations SET SCHEMA agent_private;
  END IF;
  IF to_regclass('public.checkpoints') IS NOT NULL THEN
    ALTER TABLE public.checkpoints SET SCHEMA agent_private;
  END IF;
  IF to_regclass('public.checkpoint_blobs') IS NOT NULL THEN
    ALTER TABLE public.checkpoint_blobs SET SCHEMA agent_private;
  END IF;
  IF to_regclass('public.checkpoint_writes') IS NOT NULL THEN
    ALTER TABLE public.checkpoint_writes SET SCHEMA agent_private;
  END IF;
END $$;

REVOKE ALL ON ALL TABLES IN SCHEMA agent_private FROM PUBLIC, anon, authenticated;
ALTER DEFAULT PRIVILEGES FOR ROLE postgres IN SCHEMA agent_private
  REVOKE ALL ON TABLES FROM PUBLIC, anon, authenticated;
