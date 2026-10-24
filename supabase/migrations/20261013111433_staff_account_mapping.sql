-- Recovered verbatim from hosted migration history; preserve existing columns.
ALTER TABLE public.users ADD COLUMN IF NOT EXISTS auth_user_id varchar(36);
ALTER TABLE public.users ADD COLUMN IF NOT EXISTS invitation_status varchar(32) NOT NULL DEFAULT 'active';
CREATE UNIQUE INDEX IF NOT EXISTS users_auth_user_id_key ON public.users(auth_user_id);
