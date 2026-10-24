-- Add manager contact browsing while preserving existing permissions.
-- Applied and independently verified on the hosted project on 2026-10-13.
UPDATE public.roles
SET permissions = permissions::jsonb || '["contacts:read"]'::jsonb
WHERE id = 'role-management'
  AND NOT permissions::jsonb @> '["contacts:read"]'::jsonb;
