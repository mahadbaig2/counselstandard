CREATE TABLE public.staff_accounts (
    user_id varchar(64) PRIMARY KEY REFERENCES public.users(id),
    auth_user_id varchar(36) NOT NULL UNIQUE,
    normalized_email varchar(255) NOT NULL UNIQUE,
    request_key varchar(128) UNIQUE,
    status varchar(20) NOT NULL DEFAULT 'pending' CHECK (status IN ('pending', 'ready')),
    delivery varchar(20),
    last_error varchar(255),
    provisioning_until timestamptz,
    timezone varchar(100) NOT NULL DEFAULT 'Asia/Karachi',
    onboarded_at timestamptz,
    version integer NOT NULL DEFAULT 1 CHECK (version > 0),
    created_at timestamptz NOT NULL DEFAULT now()
);
ALTER TABLE public.staff_accounts ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON public.staff_accounts FROM anon, authenticated;
COMMENT ON TABLE public.staff_accounts IS 'Private staff/Auth bindings. Access exclusively through authorized backend services.';
UPDATE public.roles
SET permissions = (permissions::jsonb || '["users:manage"]'::jsonb)::json
WHERE id = 'role-management' AND NOT permissions::jsonb @> '["users:manage"]'::jsonb;
