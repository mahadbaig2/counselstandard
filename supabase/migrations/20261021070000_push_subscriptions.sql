CREATE TABLE IF NOT EXISTS public.push_subscriptions (
 id varchar(64) PRIMARY KEY,
 user_id varchar(64) NOT NULL REFERENCES public.users(id),
 subscription json NOT NULL,
 last_checked_at timestamptz NOT NULL DEFAULT now()
);
ALTER TABLE public.push_subscriptions ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON public.push_subscriptions FROM PUBLIC, anon, authenticated;
