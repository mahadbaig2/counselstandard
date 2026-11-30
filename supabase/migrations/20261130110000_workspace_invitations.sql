CREATE TABLE public.workspace_invitations (
  id varchar(36) PRIMARY KEY,
  organization_id varchar(64) NOT NULL REFERENCES public.organizations(id),
  created_by varchar(64) NOT NULL REFERENCES public.users(id),
  email varchar(255) NOT NULL,
  role_id varchar(64) NOT NULL REFERENCES public.roles(id),
  token_digest varchar(64) NOT NULL UNIQUE,
  created_at timestamptz NOT NULL,
  expires_at timestamptz NOT NULL,
  revoked_at timestamptz,
  accepted_at timestamptz,
  accepted_by varchar(64) REFERENCES public.users(id)
);
CREATE INDEX ix_workspace_invitations_organization_id ON public.workspace_invitations(organization_id);
ALTER TABLE public.workspace_invitations ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON public.workspace_invitations FROM PUBLIC, anon, authenticated;

UPDATE public.roles SET permissions = COALESCE(permissions, '[]'::jsonb) || '["firm:team:manage"]'::jsonb
WHERE id = 'role-workspace-owner' AND NOT (COALESCE(permissions, '[]'::jsonb) ? 'firm:team:manage');
