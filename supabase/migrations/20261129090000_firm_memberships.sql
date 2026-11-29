BEGIN;

CREATE TABLE public.firm_memberships (
  user_id varchar(64) NOT NULL REFERENCES public.users(id) ON DELETE CASCADE,
  organization_id varchar(64) NOT NULL REFERENCES public.organizations(id) ON DELETE CASCADE,
  role_id varchar(64) NOT NULL REFERENCES public.roles(id),
  PRIMARY KEY (user_id, organization_id)
);

CREATE INDEX ix_firm_memberships_organization_id ON public.firm_memberships(organization_id);

ALTER TABLE public.firm_memberships ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON TABLE public.firm_memberships FROM PUBLIC, anon, authenticated;

-- Preserve existing live staff authority under one explicitly designated firm.
-- Fresh installations and fictional fixture users receive no legacy membership.
INSERT INTO public.organizations (id, name, is_test)
SELECT 'org-legacy-pilot', 'Legacy workspace', false
WHERE EXISTS (SELECT 1 FROM public.users WHERE is_test IS FALSE);

INSERT INTO public.firm_memberships (user_id, organization_id, role_id)
SELECT id, 'org-legacy-pilot', role_id
FROM public.users
WHERE is_test IS FALSE;

COMMIT;
